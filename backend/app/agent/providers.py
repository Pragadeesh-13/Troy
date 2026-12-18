"""Native Vertex Express API-key clients, per-request BYOK overrides, and provider-neutral visible text."""
from contextvars import ContextVar
from types import SimpleNamespace
from typing import Any

from langchain_google_genai import ChatGoogleGenerativeAI

from app.config import settings

LLM_OVERRIDE: ContextVar[dict[str, Any] | None] = ContextVar("troy_llm_override", default=None)


def effective_llm_settings() -> SimpleNamespace:
    """Return effective LLM settings, applying any per-request BYOK header override without mutating globals."""
    override = LLM_OVERRIDE.get() or {}
    return SimpleNamespace(
        llm_provider=override.get("llm_provider") or settings.llm_provider,
        llm_base_url=override.get("llm_base_url") or settings.llm_base_url,
        llm_model=override.get("llm_model") or settings.llm_model,
        llm_api_key=override["llm_api_key"] if "llm_api_key" in override else settings.llm_api_key,
        llm_temperature=override["llm_temperature"] if "llm_temperature" in override else settings.llm_temperature,
        enable_classifier=override["enable_classifier"] if "enable_classifier" in override else settings.enable_classifier,
        classifier_model=override.get("classifier_model") or settings.classifier_model,
        classifier_base_url=override.get("classifier_base_url") or settings.classifier_base_url,
    )


def message_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text" and not block.get("thought"):
                text = block.get("text")
                if isinstance(text, str):
                    parts.append(text)
        return "".join(parts)
    return ""


def vertex_model_name(model: str) -> str:
    for prefix in ("publishers/google/models/", "google/", "models/"):
        if model.startswith(prefix):
            return model[len(prefix):]
    return model


def get_vertex_llm(*, api_key: str | None = None, model: str | None = None,
                   temperature: float | None = None, max_tokens: int | None = None,
                   schema: dict[str, Any] | None = None) -> ChatGoogleGenerativeAI:
    cfg = effective_llm_settings()
    key = cfg.llm_api_key if api_key is None else api_key
    if not key or key in ("not-needed", "ollama"):
        raise ValueError("Enter a Google Cloud API key for Vertex AI.")
    name = vertex_model_name(model or cfg.llm_model)
    options: dict[str, Any] = {}
    if name.startswith("gemini-2.5"):
        options["thinking_budget"] = 0
    elif name.startswith("gemini-3"):
        options["thinking_level"] = "low"
    if max_tokens is not None:
        options["max_output_tokens"] = max_tokens
    if schema is not None:
        options.update(response_mime_type="application/json", response_json_schema=schema)
    # Express mode infers the project from the key. Passing project/location here
    # would switch the Google SDK to project credentials instead of API-key auth.
    client = ChatGoogleGenerativeAI(
        model=name, api_key=key, vertexai=True, api_version="v1",
        temperature=cfg.llm_temperature if temperature is None else temperature,
        include_thoughts=False, timeout=30, max_retries=1, **options,
    )
    # The integration reads Google environment variables during construction.
    # Refuse conflicting ambient credentials instead of silently using another key.
    if client.client._api_client.api_key != key:
        raise ValueError("Google environment credentials conflict with the configured Vertex API key.")
    return client
