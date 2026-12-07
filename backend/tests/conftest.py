import pytest
from app.config import settings


@pytest.fixture(autouse=True)
def storage_backend_for_test(request, monkeypatch):
    """Legacy tmp_path tests must never fall through to the running CRM database."""
    if request.node.get_closest_marker('postgres') is None:
        monkeypatch.setattr(settings, 'database_url', '')
