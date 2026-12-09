import json

import httpx
import pytest
from fastapi import HTTPException
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import ValidationError

from app.agent import providers, suggestions, classifier, graph
from app.config import settings
from app import model_config
from app.main import _serialize_messages
from app.memory.store import get_memory_conn


@pytest.fixture(autouse=True)
def provider_env(monkeypatch, tmp_path):
    for name in model_config.FIELDS:
        monkeypatch.setattr(settings, name, getattr(settings, name))
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "memory_db_path", tmp_path / "settings.db")
    for name in ("GOOGLE_API_KEY", "GEMINI_API_KEY", "GOOGLE_CLOUD_PROJECT", "GOOGLE_CLOUD_LOCATION", "GOOGLE_GENAI_USE_VERTEXAI"):
        monkeypatch.delenv(name, raising=False)
    model_config.load_model_config()


def vertex_config(**overrides):
    return model_config.ModelConfig(llm_provider="vertex", llm_model="google/gemini-3.5-flash", **overrides)


def test_legacy_saved_settings_remain_openai():
    with get_memory_conn() as conn:
        conn.execute("INSERT INTO runtime_settings VALUES ('model', ?)", (json.dumps({"llm_base_url": "http://localhost:1234/v1", "llm_model": "local-model"}),))
    model_config.load_model_config()
    assert settings.llm_provider == "openai"
    assert settings.llm_model == "local-model"


def test_switch_requires_new_key_and_never_returns_secret():
    with pytest.raises(HTTPException) as exc:
        model_config.save_config(vertex_config())
    assert exc.value.status_code == 422
    response = model_config.save_config(vertex_config(llm_api_key="fake-google-key"))
    assert response["llm_provider"] == "vertex"
    assert response["llm_model"] == "gemini-3.5-flash"
    assert response["has_api_key"] is True
    assert "fake-google-key" not in json.dumps(response)
    model_config.save_config(vertex_config())
    assert settings.llm_api_key == "fake-google-key"
    model_config.load_model_config()
    assert settings.llm_provider == "vertex"


def test_vertex_rejects_local_classifier():
    with pytest.raises(ValidationError):
        vertex_config(enable_classifier=True, classifier_model="local-qwen")


def test_visible_text_excludes_thoughts_and_serializes_for_chat():
    content = [{"type": "thinking", "thinking": "private"}, {"type": "text", "text": "Hello"}, {"type": "text", "text": "private", "thought": True}]
    assert providers.message_text(content) == "Hello"
    assert _serialize_messages([AIMessage(content=content)])[0]["content"] == "Hello"


async def test_native_vertex_auth_tool_calls_and_streaming(monkeypatch):
    requests = []
    response = {"candidates": [{"content": {"role": "model", "parts": [{"text": "Account found"}]}, "finishReason": "STOP"}]}

    def handler(request):
        requests.append(request)
        if "streamGenerateContent" in str(request.url):
            return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, text="data: " + json.dumps(response) + "\n\n")
        return httpx.Response(200, json=response)

    monkeypatch.setattr(providers, "ChatGoogleGenerativeAI", lambda **kwargs: ChatGoogleGenerativeAI(**kwargs, client_args={"transport": httpx.MockTransport(handler)}))
    llm = providers.get_vertex_llm(api_key="fake-google-key", model="google/gemini-3.5-flash", streaming=True)
    bound = llm.bind_tools([{"type": "function", "function": {"name": "get_account", "description": "Get account", "parameters": {"type": "object", "properties": {"id": {"type": "string"}}}}}])
    result = await bound.ainvoke([HumanMessage(content="Check my account")])
    assert providers.message_text(result.content) == "Account found"
    chunks = [chunk async for chunk in bound.astream([HumanMessage(content="Check my account")])]
    assert "".join(providers.message_text(chunk.content) for chunk in chunks) == "Account found"
    for request in requests:
        assert "streamGenerateContent" in request.url.path
        assert request.url.host == "aiplatform.googleapis.com"
        assert "/projects/" not in request.url.path
        assert request.headers["x-goog-api-key"] == "fake-google-key"
        assert "authorization" not in request.headers
        assert "tools" in json.loads(request.content)
    await llm.client.aio.aclose()
    llm.client.close()


async def test_native_tool_results_preserve_gemini_thought_signatures(monkeypatch):
    requests = []
    def handler(request):
        requests.append(json.loads(request.content))
        parts = [{"functionCall": {"name": "get_account", "args": {"id": "usr_001"}}, "thoughtSignature": "dGVzdA=="}] if len(requests) == 1 else [{"text": "Account reviewed"}]
        return httpx.Response(200, json={"candidates": [{"content": {"role": "model", "parts": parts}, "finishReason": "STOP"}]})
    monkeypatch.setattr(providers, "ChatGoogleGenerativeAI", lambda **kwargs: ChatGoogleGenerativeAI(**kwargs, client_args={"transport": httpx.MockTransport(handler)}))
    llm = providers.get_vertex_llm(api_key="fake-google-key", model="gemini-3.5-flash")
    bound = llm.bind_tools([{"type": "function", "function": {"name": "get_account", "description": "Get account", "parameters": {"type": "object", "properties": {"id": {"type": "string"}}}}}])
    user = HumanMessage(content="Review my account")
    call = await bound.ainvoke([user])
    assert call.tool_calls[0]["name"] == "get_account"
    result = await bound.ainvoke([user, call, ToolMessage(content='{"status":"active"}', name="get_account", tool_call_id=call.tool_calls[0]["id"])])
    assert providers.message_text(result.content) == "Account reviewed"
    assert any(part.get("thoughtSignature") == "dGVzdA==" for message in requests[1]["contents"] for part in message["parts"])
    assert any("functionResponse" in part for message in requests[1]["contents"] for part in message["parts"])
    await llm.client.aio.aclose()
    llm.client.close()


async def test_vertex_suggestions_and_classifier_use_native_schema(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "vertex")
    monkeypatch.setattr(settings, "llm_model", "gemini-3.5-flash")
    monkeypatch.setattr(settings, "enable_classifier", True)
    monkeypatch.setattr(settings, "classifier_model", "gemini-3.5-flash")
    captured = []
    class Fake:
        async def ainvoke(self, messages):
            return AIMessage(content='{"suggestions":["The app keeps crashing"], "categories":["account_auth"]}')
    def factory(**kwargs):
        captured.append(kwargs)
        return Fake()
    monkeypatch.setattr(suggestions, "get_vertex_llm", factory)
    monkeypatch.setattr(classifier, "get_vertex_llm", factory)
    assert await suggestions.generate_quick_replies("Crash", "What happens?") == ["The app keeps crashing"]
    assert await classifier.classify_categories("I cannot sign in") == ["account_auth"]
    assert all("schema" in args and "extra_body" not in args for args in captured)
    def streaming_vertex(**kwargs):
        assert kwargs == {"streaming": True}
        return "vertex-client"
    monkeypatch.setattr(graph, "get_vertex_llm", streaming_vertex)
    assert graph.get_default_llm() == "vertex-client"


async def test_connection_test_uses_generation_and_hides_provider_errors(monkeypatch):
    captured = {}
    class Fake:
        async def ainvoke(self, prompt):
            captured["prompt"] = prompt
            raise RuntimeError("secret-key-in-provider-error")
    def factory(**kwargs):
        captured.update(kwargs)
        return Fake()
    monkeypatch.setattr(model_config, "get_vertex_llm", factory)
    with pytest.raises(HTTPException) as exc:
        await model_config.test_config(vertex_config(llm_api_key="fake-key"))
    assert "secret-key-in-provider-error" not in str(exc.value.detail)
    assert captured["api_key"] == "fake-key"
    assert captured["prompt"] == "Reply with OK."
