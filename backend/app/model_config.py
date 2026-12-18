"""Authenticated model settings, persisted independently of environment files."""
import json
import re
from typing import Literal
from urllib.parse import urlsplit
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from app.config import settings
from app.agent.providers import get_vertex_llm, vertex_model_name
from app.memory.store import get_memory_conn

router = APIRouter(prefix='/api/model-config')
FIELDS = ('llm_provider', 'llm_base_url', 'llm_model', 'llm_api_key', 'llm_temperature', 'enable_classifier', 'classifier_model', 'classifier_base_url')

class ModelConfig(BaseModel):
    llm_provider: Literal["openai", "vertex"] = "openai"
    llm_base_url: str = "http://host.docker.internal:1234/v1"
    llm_model: str = Field(min_length=1, max_length=200)
    llm_api_key: str | None = Field(default=None, max_length=4096)
    llm_temperature: float = Field(default=0.1, ge=0, le=2)
    enable_classifier: bool = False
    classifier_model: str = Field(default='', max_length=200)
    classifier_base_url: str = ''

    @field_validator('llm_base_url', 'classifier_base_url')
    @classmethod
    def valid_url(cls, value, info):
        value = value.strip().rstrip('/')
        if not value and info.field_name == 'classifier_base_url':
            return value
        url = urlsplit(value)
        if url.scheme not in ('http', 'https') or not url.hostname or url.username or url.password or url.query or url.fragment:
            raise ValueError('Use an HTTP or HTTPS API URL without embedded credentials, query, or fragment.')
        return value

    @field_validator('llm_model')
    @classmethod
    def valid_model(cls, value):
        if not value.strip():
            raise ValueError('Model name is required.')
        return value.strip()

    @model_validator(mode="after")
    def valid_provider_models(self):
        if self.llm_provider == "vertex":
            self.llm_model = vertex_model_name(self.llm_model.strip())
            if not re.fullmatch(r"gemini-[a-zA-Z0-9.-]+", self.llm_model):
                raise ValueError("Enter a Gemini model ID, for example gemini-3.5-flash.")
            if self.enable_classifier:
                self.classifier_model = vertex_model_name(self.classifier_model.strip())
                if not re.fullmatch(r"gemini-[a-zA-Z0-9.-]+", self.classifier_model):
                    raise ValueError("Choose a Gemini classifier model or disable the separate classifier.")
        return self


def effective_api_key(body: ModelConfig) -> str:
    if body.llm_provider != settings.llm_provider and not body.llm_api_key:
        raise HTTPException(422, "Enter a new API key when changing providers.")
    key = settings.llm_api_key if body.llm_api_key is None else body.llm_api_key.strip()
    if body.llm_provider == "vertex" and (not key or key in ("not-needed", "ollama")):
        raise HTTPException(422, "Enter your Google Cloud API key for Vertex AI.")
    return key


def load_model_config():
    with get_memory_conn() as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS runtime_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
        row = conn.execute("SELECT value FROM runtime_settings WHERE key='model'").fetchone()
    if row:
        body = ModelConfig.model_validate_json(row['value'])
        settings.__dict__.update(body.model_dump(exclude_none=True))


@router.get('')
def get_config():
    return {
        **{k: getattr(settings, k) for k in FIELDS if k != 'llm_api_key'},
        'has_api_key': bool(settings.llm_api_key),
        'server_config_locked': settings.lock_server_model_config,
    }


@router.put('')
def save_config(body: ModelConfig):
    if body.enable_classifier and not body.classifier_model.strip():
        raise HTTPException(422, 'Enter a classifier model or disable the classifier.')
    data = body.model_dump(exclude_none=True)
    data["llm_api_key"] = effective_api_key(body)
    with get_memory_conn() as conn:
        conn.execute("INSERT INTO runtime_settings (key, value) VALUES ('model', ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value", (json.dumps(data),))
    settings.__dict__.update(data)
    return get_config()


@router.post('/test')
async def test_config(body: ModelConfig):
    key = effective_api_key(body)
    if body.llm_provider == "vertex":
        try:
            llm = get_vertex_llm(api_key=key, model=body.llm_model, temperature=0, max_tokens=128)
            await llm.ainvoke("Reply with OK.")
        except Exception as exc:
            code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
            if code in (401, 403):
                raise HTTPException(502, "Vertex denied access. Check the API key, API restrictions, enabled API, and billing.") from None
            if code == 404:
                raise HTTPException(502, "Vertex model not found. Check the model ID and its availability for your account.") from None
            if code == 429:
                raise HTTPException(502, "Vertex quota exceeded. Check your project's quota and billing.") from None
            raise HTTPException(502, "Could not connect to Vertex AI. Check the Google Cloud key, model, API access, and billing.") from None
        return {"models": [body.llm_model], "model_available": True, "message": "Connected. Vertex AI accepted your API key and model."}
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=False) as client:
            response = await client.get(body.llm_base_url + '/models', headers={'Authorization': 'Bearer ' + key} if key else {})
            response.raise_for_status()
            data = response.json()
        models = [str(m['id']) for m in data.get('data', []) if isinstance(m, dict) and 'id' in m][:100]
    except (httpx.HTTPError, ValueError, TypeError, AttributeError):
        raise HTTPException(502, 'Could not list models. Check the server, API URL, and API key. For a model on this computer use host.docker.internal instead of localhost.')
    return {'models': models, 'model_available': body.llm_model in models}
