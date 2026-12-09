"""Run with DATABASE_URL against a seeded local PostgreSQL demo database."""
import time
import pytest
from fastapi.testclient import TestClient
from app.config import settings
from app.main import app
from app.memory.store import get_memory_conn
from app.crm_postgres import customer_scope
from simulator.db import get_crm_conn

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not settings.database_url, reason='Requires local PostgreSQL')]

@pytest.fixture
def client(tmp_path, monkeypatch):
    for field, filename in [('memory_db_path', 'memory.db'), ('checkpoint_db_path', 'checkpoints.db'), ('data_dir', 'data')]:
        monkeypatch.setattr(settings, field, tmp_path / filename)
    with TestClient(app) as client:
        yield client


def sign_in(client, role='customer'):
    email = {'customer':'alex.login@example.com','support':'support@troy.local','admin':'admin@troy.local'}[role]
    password = {'customer':'TroyCustomer!2026','support':'TroySupport!2026','admin':'TroyAdmin!2026'}[role]
    response = client.post('/api/auth/login', json={'email':email,'password':password,'portal':role})
    if response.status_code == 200:
        client.headers['Authorization'] = 'Bearer ' + response.json()['token']
    return response


def test_customer_cannot_access_other_records_or_approve(client):
    assert client.get('/api/crm/users').status_code == 401
    assert sign_in(client).status_code == 200
    users = client.get('/api/crm/users').json()['users']
    assert len(users) == 1 and users[0]['email'] == 'alex.login@example.com'
    assert client.get('/api/memory/claire.billing@example.com').status_code == 403
    assert client.post('/api/approvals/any', json={'approved':True}).status_code == 403
    assert client.patch('/api/database/customers/usr_001', json={'name':'Changed'}).status_code == 403
    with get_memory_conn() as conn:
        conn.execute('INSERT INTO auth_threads VALUES (?, ?)', ('other-thread', 'usr_002'))
    assert client.get('/api/threads/other-thread').status_code == 403


def test_support_and_admin_permissions(client):
    assert sign_in(client,'support').status_code == 200
    assert client.get('/api/tickets').status_code == 200
    assert client.patch('/api/database/customers/usr_001',json={'name':'Changed'}).status_code == 403
    assert sign_in(client,'admin').status_code == 200
    assert len(client.get('/api/crm/users').json()['users']) > 1
    original = next(u for u in client.get('/api/crm/users').json()['users'] if u['id']=='usr_001')
    try:
        assert client.patch('/api/database/customers/usr_001',json={'name':'Admin persistence test','phone':original['phone']}).status_code == 200
        with get_crm_conn() as conn:
            assert conn.execute('SELECT name FROM users WHERE id=?', ('usr_001',)).fetchone()['name'] == 'Admin persistence test'
    finally:
        with get_crm_conn() as conn:
            conn.execute('UPDATE users SET name=? WHERE id=?', (original['name'],'usr_001'))


def test_sessions_wrong_portal_no_expiry_and_bearer_required(client):
    assert client.post('/api/auth/login',json={'email':'alex.login@example.com','password':'TroyCustomer!2026','portal':'support'}).status_code == 401
    response = sign_in(client)
    assert response.status_code == 200 and 'set-cookie' not in response.headers
    assert client.post('/api/tickets/typing',json={'thread_id':'x','user_email':'other'},headers={'origin':'https://remote-preview.example', 'authorization':''}).status_code == 401
    with get_memory_conn() as conn:
        conn.execute('UPDATE auth_sessions SET expires_at=?',(time.time()-1,))
        row=conn.execute('SELECT password_hash FROM auth_accounts LIMIT 1').fetchone()
        assert row['password_hash'] != 'TroyCustomer!2026'
    assert client.get('/api/auth/me').status_code == 200
    assert response.json()['token']
    assert client.post('/api/auth/logout').status_code == 200
    assert client.get('/api/auth/me').status_code == 401


def test_database_tool_scope_blocks_foreign_customer_reads_and_writes():
    token=customer_scope.set('usr_001')
    try:
        with get_crm_conn() as conn:
            assert conn.execute('SELECT * FROM users WHERE id=?',('usr_002',)).fetchone() is None
            result=conn.execute('UPDATE users SET name=? WHERE id=?',('Must not change','usr_002'))
            assert result.rowcount == 0
            assert all(row['user_id']=='usr_001' for row in conn.execute('SELECT * FROM orders').fetchall())
    finally:
        customer_scope.reset(token)


def test_email_availability_is_global_without_disclosing_foreign_account():
    from app.mcp_server.tools_account import check_email_availability
    token = customer_scope.set('usr_005')
    try:
        result = check_email_availability('taken@example.com')
        assert result['available'] is False
        assert result['conflict_user_id'] is None
        assert check_email_availability('fresh-evaluation@example.com')['available'] is True
    finally:
        customer_scope.reset(token)


def test_demo_portals_and_cookie_auth_removed(client, monkeypatch):
    accounts = client.get('/api/auth/demo-accounts').json()['customers']
    assert accounts and set(accounts[0]) == {'name', 'customer_id'}
    for portal in ('customer', 'support', 'admin'):
        response = client.post('/api/auth/demo', json={'portal':portal,'customer_id':accounts[0]['customer_id']})
        assert response.status_code == 200
        assert 'set-cookie' not in response.headers
        token = response.json()['token']
        client.headers.pop('Authorization', None)
        client.cookies.set('troy_session', token)
        assert client.get('/api/auth/me').status_code == 401
        client.headers['Authorization'] = 'Bearer ' + token
        assert client.get('/api/auth/me').json()['role'] == portal
        assert client.post('/api/auth/logout').status_code == 200
        assert client.get('/api/auth/me').status_code == 401
    monkeypatch.setattr(settings, 'enable_demo_login', False)
    assert client.post('/api/auth/demo',json={'portal':'admin'}).status_code == 404
    assert client.get('/api/auth/demo-accounts').status_code == 404


def test_model_config_all_roles_persisted_and_key_redacted(client, monkeypatch):
    from app.model_config import FIELDS, load_model_config
    for field in FIELDS:
        monkeypatch.setattr(settings, field, getattr(settings, field))
    assert client.get('/api/model-config').status_code == 401
    assert sign_in(client).status_code == 200
    assert client.get('/api/model-config').status_code == 200
    assert sign_in(client, 'support').status_code == 200
    assert client.get('/api/model-config').status_code == 200
    assert sign_in(client, 'admin').status_code == 200
    data = dict(llm_base_url='http://host.docker.internal:11434/v1', llm_model='test-model', llm_api_key='private-test-key', enable_classifier=False)
    for role in ('customer', 'support', 'admin'):
        assert sign_in(client, role).status_code == 200
        assert client.put('/api/model-config', json=data).status_code == 200
    response = client.put('/api/model-config', json=data)
    assert response.status_code == 200
    assert response.json()['has_api_key'] is True
    assert 'private-test-key' not in response.text and 'llm_api_key' not in response.json()
    assert settings.llm_model == 'test-model'
    settings.llm_model = 'changed'
    load_model_config()
    assert settings.llm_model == 'test-model'
    data['llm_api_key'] = None
    assert client.put('/api/model-config', json=data).status_code == 200
    assert settings.llm_api_key == 'private-test-key'
    data['llm_base_url'] = 'file:///tmp/model'
    assert client.put('/api/model-config', json=data).status_code == 422
