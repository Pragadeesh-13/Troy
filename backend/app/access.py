import json
from fastapi import Request
from fastapi.responses import JSONResponse
from app.auth import current_user
from app.memory.store import get_memory_conn
from app.crm_postgres import customer_scope


async def protect(request: Request, call_next):
    path = request.url.path
    if not path.startswith('/api/') or path in ('/api/auth/login', '/api/auth/me', '/api/auth/logout', '/api/auth/demo', '/api/auth/demo-accounts') or request.method == 'OPTIONS':
        return await call_next(request)
    user = current_user(request)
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
            with get_memory_conn() as conn:
                row = conn.execute('SELECT customer_id FROM auth_threads WHERE thread_id=?', (thread,)).fetchone()
                if row and row['customer_id'] != user['customer_id']:
                    return JSONResponse({'detail': 'Access denied.'}, 403)
                if not row:
                    from app.memory.store import get_support_ticket
                    ticket = get_support_ticket(thread)
                    if ticket and ticket['user_email'].lower() != user['email'].lower():
                        return JSONResponse({'detail': 'Access denied.'}, 403)
                    if path.startswith('/api/threads/') and not ticket:
                        return JSONResponse({'detail': 'Conversation not found.'}, 404)
                    conn.execute('INSERT INTO auth_threads VALUES (?, ?)', (thread, user['customer_id']))
    request.state.user = user
    token = customer_scope.set(user['customer_id'] if user['role'] == 'customer' else None)
    try:
        response = await call_next(request)
        return response
    finally:
        customer_scope.reset(token)
