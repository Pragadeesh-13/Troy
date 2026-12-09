"""Native Vertex Express API-key clients and provider-neutral visible text."""
from typing import Any

from langchain_google_genai import ChatGoogleGenerativeAI

from app.config import settings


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
                   schema: dict[str, Any] | None = None, streaming: bool = False) -> ChatGoogleGenerativeAI:
    key = settings.llm_api_key if api_key is None else api_key
    if not key or key in ("not-needed", "ollama"):
        raise ValueError("Enter a Google Cloud API key for Vertex AI.")
    name = vertex_model_name(model or settings.llm_model)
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
        temperature=settings.llm_temperature if temperature is None else temperature,
        include_thoughts=False, streaming=streaming, timeout=60 if streaming else 30, max_retries=1, **options,
    )
    # The integration reads Google environment variables during construction.
    # Refuse conflicting ambient credentials instead of silently using another key.
    if client.client._api_client.api_key != key:
        raise ValueError("Google environment credentials conflict with the configured Vertex API key.")
    return client
