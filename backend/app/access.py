import json
import anyio
from fastapi import Request
from fastapi.responses import JSONResponse
from app.auth import current_user
from app.memory.store import get_memory_conn
from app.crm_postgres import customer_scope


def _authorize_thread(thread: str, user: dict, is_thread_path: bool) -> JSONResponse | None:
    """Check/register thread ownership using a single connection checkout."""
    with get_memory_conn() as conn:
        row = conn.execute('SELECT customer_id FROM auth_threads WHERE thread_id=?', (thread,)).fetchone()
        if row and row['customer_id'] != user['customer_id']:
            return JSONResponse({'detail': 'Access denied.'}, 403)
        if not row:
            ticket = conn.execute('SELECT user_email FROM support_tickets WHERE thread_id=?', (thread,)).fetchone()
            if ticket and str(ticket['user_email'] or '').lower() != user['email'].lower():
                return JSONResponse({'detail': 'Access denied.'}, 403)
            if is_thread_path and not ticket:
                return JSONResponse({'detail': 'Conversation not found.'}, 404)
            conn.execute('INSERT INTO auth_threads (thread_id, customer_id) VALUES (?, ?) ON CONFLICT (thread_id) DO NOTHING', (thread, user['customer_id']))
    return None


async def protect(request: Request, call_next):
    path = request.url.path
    if not path.startswith('/api/') or path in ('/api/auth/login', '/api/auth/me', '/api/auth/logout', '/api/auth/demo', '/api/auth/demo-accounts') or request.method == 'OPTIONS':
        return await call_next(request)
    user = await anyio.to_thread.run_sync(current_user, request)
    if not user:
        return JSONResponse({'detail': 'Sign in to continue.'}, 401)
    if request.method not in ('GET', 'HEAD'):
        origin = request.headers.get('origin')
        from app.config import settings
        if origin and origin not in [x.strip() for x in settings.allowed_origins.split(',')]:
            return JSONResponse({'detail': 'Origin not allowed.'}, 403)
    admin_only = path.startswith('/api/admin') or path.startswith('/api/database')
    if admin_only and user['role'] != 'admin':
        return JSONResponse({'detail': 'Administrator access required.'}, 403)
    from app.config import settings
    if settings.lock_server_model_config and request.method == 'PUT' and path == '/api/model-config' and user['role'] != 'admin':
        return JSONResponse({'detail': 'Only administrators can change the server default. Use personal BYOK mode in your browser instead.'}, 403)
    if user['role'] == 'customer':
        from app.config import settings
        if not settings.database_url:
            return JSONResponse({'detail': 'Customer portal requires PostgreSQL. Configure DATABASE_URL.'}, 503)
        if (request.method == 'DELETE' and path.startswith('/api/tickets/')) or path.startswith('/api/approvals') or path in ('/api/tickets/clear', '/api/metrics') or path.endswith(('/reply', '/close', '/troy-mode')):
            return JSONResponse({'detail': 'Support access required.'}, 403)
        if path.startswith('/api/memory/') and path.split('/api/memory/', 1)[1].lower() != user['email'].lower():
            return JSONResponse({'detail': 'Access denied.'}, 403)
        body = None
        if request.method == 'POST':
            try:
                body = await request.json()
            except (ValueError, UnicodeDecodeError):
                return JSONResponse({'detail': 'Invalid request body.'}, 400)
            if isinstance(body, dict) and path in ('/api/chat', '/api/chat/stream', '/api/tickets/typing'):
                body['user_email'] = user['email']
                request._body = json.dumps(body).encode()
        thread = body.get('thread_id') if isinstance(body, dict) else None
        if path.startswith('/api/threads/'):
            thread = path.split('/api/threads/', 1)[1].split('/', 1)[0]
        if thread:
            denied = await anyio.to_thread.run_sync(_authorize_thread, thread, user, path.startswith('/api/threads/'))
            if denied is not None:
                return denied
    request.state.user = user
    token = customer_scope.set(user['customer_id'] if user['role'] == 'customer' else None)
    byok_token = None
    byok_provider = (request.headers.get('x-troy-llm-provider') or '').strip().lower()
    byok_model = (request.headers.get('x-troy-llm-model') or '').strip()
    if byok_provider in ('openai', 'vertex') and byok_model:
        from urllib.parse import urlsplit
        from app.agent.providers import LLM_OVERRIDE
        override = {
            'llm_provider': byok_provider,
            'llm_model': byok_model[:200],
            'enable_classifier': False,
        }
        byok_key = (request.headers.get('x-troy-llm-api-key') or '').strip()
        if byok_key:
            override['llm_api_key'] = byok_key[:4096]
        byok_url = (request.headers.get('x-troy-llm-base-url') or '').strip().rstrip('/')
        if byok_provider == 'openai' and byok_url:
            parsed = urlsplit(byok_url)
            if parsed.scheme in ('http', 'https') and parsed.hostname and not parsed.username and not parsed.password:
                override['llm_base_url'] = byok_url
        byok_temp = request.headers.get('x-troy-llm-temperature')
        if byok_temp is not None:
            try:
                t_val = float(byok_temp)
                if 0.0 <= t_val <= 2.0:
                    override['llm_temperature'] = t_val
            except ValueError:
                pass
        byok_token = LLM_OVERRIDE.set(override)
    try:
        response = await call_next(request)
        return response
    finally:
        customer_scope.reset(token)
        if byok_token is not None:
            from app.agent.providers import LLM_OVERRIDE
            LLM_OVERRIDE.reset(byok_token)
