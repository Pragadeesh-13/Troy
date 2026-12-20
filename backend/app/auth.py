"""Demo accounts with hashed passwords and opaque bearer sessions."""
import hashlib
import os
import secrets
import threading
import time
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel
from app.config import settings
from simulator.db import get_crm_conn
from app.memory.store import get_memory_conn

router = APIRouter(prefix='/api/auth')

# Short-lived cache so polling/streaming clients don't hit the session table on every request.
# Multi-worker deployments disable the cache because logout can only invalidate the worker
# that served it; single-worker deployments keep logout/DB lookups race-free via the lock+epoch.
_SESSION_CACHE: dict[tuple[str, str], tuple[float, dict]] = {}
_SESSION_CACHE_TTL = 15.0
_SESSION_CACHE_LOCK = threading.Lock()
_SESSION_CACHE_EPOCH = 0


def _session_cache_ttl() -> float:
    try:
        workers = int(os.environ.get('WEB_CONCURRENCY', '1').strip())
    except ValueError:
        workers = 1
    return 0.0 if workers > 1 else _SESSION_CACHE_TTL


def _db_cache_scope() -> str:
    return str(settings.database_url or settings.memory_db_path)


def _invalidate_session(token_hash: str | None = None) -> None:
    global _SESSION_CACHE_EPOCH
    with _SESSION_CACHE_LOCK:
        _SESSION_CACHE_EPOCH += 1
        if token_hash is None:
            _SESSION_CACHE.clear()
        else:
            for key in list(_SESSION_CACHE):
                if key[1] == token_hash:
                    _SESSION_CACHE.pop(key, None)


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()


def init_auth():
    _invalidate_session()
    with get_crm_conn() as crm:
        customers = crm.execute('SELECT id, email, name FROM users').fetchall()
    accounts = [(u['email'], u['id'], u['name'], 'customer', 'TroyCustomer!2026') for u in customers]
    accounts += [('support@troy.local', None, 'Support Specialist', 'support', 'TroySupport!2026'), ('admin@troy.local', None, 'Troy Administrator', 'admin', 'TroyAdmin!2026')]
    with get_memory_conn() as conn:
        conn.executescript('''CREATE TABLE IF NOT EXISTS auth_accounts (
            email TEXT PRIMARY KEY, customer_id TEXT, name TEXT NOT NULL,
            role TEXT NOT NULL, salt TEXT NOT NULL, password_hash TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS auth_sessions (
            token_hash TEXT PRIMARY KEY, email TEXT NOT NULL, expires_at REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS auth_threads (
            thread_id TEXT PRIMARY KEY, customer_id TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS auth_attempts (
            client TEXT PRIMARY KEY, count INTEGER NOT NULL, started REAL NOT NULL);''')
        for email, uid, name, role, password in accounts:
            salt = secrets.token_hex(16)
            conn.execute('INSERT INTO auth_accounts (email, customer_id, name, role, salt, password_hash) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (email) DO NOTHING', (email, uid, name, role, salt, password_hash(password, salt)))


def current_user(request):
    token = request.headers.get('authorization', '').removeprefix('Bearer ')
    if not token:
        return None
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    ttl = _session_cache_ttl()
    cache_key = (_db_cache_scope(), token_hash)
    now = time.monotonic()
    if ttl > 0:
        with _SESSION_CACHE_LOCK:
            cached = _SESSION_CACHE.get(cache_key)
            if cached and now - cached[0] < ttl:
                return dict(cached[1])
            epoch = _SESSION_CACHE_EPOCH
    else:
        with _SESSION_CACHE_LOCK:
            epoch = _SESSION_CACHE_EPOCH
    with get_memory_conn() as conn:
        row = conn.execute('SELECT a.email, a.customer_id, a.name, a.role FROM auth_sessions s JOIN auth_accounts a ON a.email=s.email WHERE s.token_hash=?', (token_hash,)).fetchone()
    if not row:
        with _SESSION_CACHE_LOCK:
            _SESSION_CACHE.pop(cache_key, None)
        return None
    user = dict(row)
    if ttl > 0:
        with _SESSION_CACHE_LOCK:
            # Don't resurrect a session that was logged out while the DB lookup was in flight.
            if epoch == _SESSION_CACHE_EPOCH:
                if len(_SESSION_CACHE) >= 1024:
                    _SESSION_CACHE.clear()
                _SESSION_CACHE[cache_key] = (now, user)
    return dict(user)


class Login(BaseModel):
    email: str
    password: str
    portal: str = 'customer'


@router.post('/login')
def login(body: Login, request: Request, response: Response):
    client = request.client.host if request.client else 'unknown'
    with get_memory_conn() as conn:
        now = time.time()
        attempt = conn.execute('SELECT * FROM auth_attempts WHERE client=?', (client,)).fetchone()
        if attempt and now-attempt['started'] < 60 and attempt['count'] >= 10:
            raise HTTPException(429, 'Too many attempts. Try again in a minute.')
        count = attempt['count']+1 if attempt and now-attempt['started'] < 60 else 1
        started = attempt['started'] if attempt and now-attempt['started'] < 60 else now
        conn.execute('INSERT INTO auth_attempts (client, count, started) VALUES (?, ?, ?) ON CONFLICT (client) DO UPDATE SET count = excluded.count, started = excluded.started', (client, count, started))
        conn.commit()
        row = conn.execute('SELECT * FROM auth_accounts WHERE lower(email)=?', (body.email.strip().lower(),)).fetchone()
        valid = row and secrets.compare_digest(row['password_hash'], password_hash(body.password, row['salt']))
        allowed = {'customer': {'customer'}, 'support': {'support', 'admin'}, 'admin': {'admin'}}
        if not valid or row['role'] not in allowed.get(body.portal, set()):
            raise HTTPException(401, 'Invalid credentials for this portal.')
        token = secrets.token_urlsafe(32)
        conn.execute('INSERT INTO auth_sessions VALUES (?, ?, ?)', (hashlib.sha256(token.encode()).hexdigest(), row['email'], 0))
        conn.execute('DELETE FROM auth_attempts WHERE client=?', (client,))
    return {**{k: row[k] for k in ('email', 'customer_id', 'name', 'role')}, 'token': token}


@router.get('/me')
def me(request: Request):
    user = current_user(request)
    if not user:
        raise HTTPException(401, 'Sign in to continue.')
    return user


@router.post('/logout')
def logout(request: Request, response: Response):
    token = request.headers.get('authorization', '').removeprefix('Bearer ')
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    with get_memory_conn() as conn:
        conn.execute('DELETE FROM auth_sessions WHERE token_hash=?', (token_hash,))
    _invalidate_session(token_hash)
    return {'ok': True}


class DemoLogin(BaseModel):
    portal: str
    customer_id: str | None = None


def require_demo():
    from app.config import settings
    if not settings.enable_demo_login:
        raise HTTPException(404, "Demo login is disabled.")


@router.get('/demo-accounts')
def demo_accounts():
    require_demo()
    with get_memory_conn() as conn:
        rows = conn.execute("SELECT customer_id, name FROM auth_accounts WHERE role='customer' ORDER BY name").fetchall()
    return {'customers': [dict(r) for r in rows]}


@router.post('/demo')
def demo_login(body: DemoLogin):
    require_demo()
    with get_memory_conn() as conn:
        if body.portal == 'customer':
            row = conn.execute("SELECT * FROM auth_accounts WHERE role='customer' AND customer_id=?", (body.customer_id,)).fetchone()
        elif body.portal in ('support', 'admin'):
            row = conn.execute("SELECT * FROM auth_accounts WHERE role=? ORDER BY email LIMIT 1", (body.portal,)).fetchone()
        else:
            raise HTTPException(422, 'Unknown portal.')
        if not row:
            raise HTTPException(404, 'Demo account not found.')
        token = secrets.token_urlsafe(32)
        conn.execute('INSERT INTO auth_sessions VALUES (?, ?, ?)', (hashlib.sha256(token.encode()).hexdigest(), row['email'], 0))
    return {**{k: row[k] for k in ('email', 'customer_id', 'name', 'role')}, 'token': token}
