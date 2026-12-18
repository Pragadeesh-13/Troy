"""Demo accounts with hashed passwords and opaque bearer sessions."""
import hashlib
import secrets
import time
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel
from simulator.db import get_crm_conn
from app.memory.store import get_memory_conn

router = APIRouter(prefix='/api/auth')


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()


def init_auth():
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
        with get_crm_conn() as crm:
            customers = crm.execute('SELECT id, email, name FROM users').fetchall()
        accounts = [(u['email'], u['id'], u['name'], 'customer', 'TroyCustomer!2026') for u in customers]
        accounts += [('support@troy.local', None, 'Support Specialist', 'support', 'TroySupport!2026'), ('admin@troy.local', None, 'Troy Administrator', 'admin', 'TroyAdmin!2026')]
        for email, uid, name, role, password in accounts:
            salt = secrets.token_hex(16)
            conn.execute('INSERT INTO auth_accounts (email, customer_id, name, role, salt, password_hash) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (email) DO NOTHING', (email, uid, name, role, salt, password_hash(password, salt)))


def current_user(request):
    token = request.headers.get('authorization', '').removeprefix('Bearer ')
    with get_memory_conn() as conn:
        row = conn.execute('SELECT a.email, a.customer_id, a.name, a.role FROM auth_sessions s JOIN auth_accounts a ON a.email=s.email WHERE s.token_hash=?', (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
    return dict(row) if row else None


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
    with get_memory_conn() as conn:
        conn.execute('DELETE FROM auth_sessions WHERE token_hash=?', (hashlib.sha256(token.encode()).hexdigest(),))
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
