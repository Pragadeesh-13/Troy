"""Authenticated model settings, persisted independently of environment files."""
import json
from urllib.parse import urlsplit
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator
from app.config import settings
from app.memory.store import get_memory_conn

router = APIRouter(prefix='/api/model-config')
FIELDS = ('llm_base_url', 'llm_model', 'llm_api_key', 'llm_temperature', 'enable_classifier', 'classifier_model', 'classifier_base_url')

class ModelConfig(BaseModel):
    llm_base_url: str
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


def load_model_config():
    with get_memory_conn() as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS runtime_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
        row = conn.execute("SELECT value FROM runtime_settings WHERE key='model'").fetchone()
    if row:
        body = ModelConfig.model_validate_json(row['value'])
        settings.__dict__.update(body.model_dump(exclude_none=True))


@router.get('')
def get_config():
    return {**{k: getattr(settings, k) for k in FIELDS if k != 'llm_api_key'}, 'has_api_key': bool(settings.llm_api_key)}


@router.put('')
def save_config(body: ModelConfig):
    if body.enable_classifier and not body.classifier_model.strip():
        raise HTTPException(422, 'Enter a classifier model or disable the classifier.')
    data = body.model_dump(exclude_none=True)
    data.setdefault('llm_api_key', settings.llm_api_key)
    with get_memory_conn() as conn:
        conn.execute("INSERT OR REPLACE INTO runtime_settings VALUES ('model', ?)", (json.dumps(data),))
    settings.__dict__.update(data)
    return get_config()


@router.post('/test')
async def test_config(body: ModelConfig):
    key = body.llm_api_key if body.llm_api_key is not None else settings.llm_api_key
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=False) as client:
            response = await client.get(body.llm_base_url + '/models', headers={'Authorization': 'Bearer ' + key} if key else {})
            response.raise_for_status()
            data = response.json()
        models = [str(m['id']) for m in data.get('data', []) if isinstance(m, dict) and 'id' in m][:100]
    except (httpx.HTTPError, ValueError, TypeError, AttributeError):
        raise HTTPException(502, 'Could not list models. Check the server, API URL, and API key. For a model on this computer use host.docker.internal instead of localhost.')
    return {'models': models, 'model_available': body.llm_model in models}
