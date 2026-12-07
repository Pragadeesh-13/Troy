const base = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
export function authFetch(input: RequestInfo | URL, init: RequestInit = {}) {
  const headers = new Headers(init.headers);
  const token = typeof window !== 'undefined' ? sessionStorage.getItem('troy_token') : null;
  if (token) headers.set('Authorization', `Bearer ${token}`);
  return fetch(input, { ...init, headers, credentials: 'omit' });
}
export function saveToken(token: string) {
  sessionStorage.setItem('troy_token', token);
}
export async function signOut() {
  const response = await authFetch(`${base}/api/auth/logout`, { method: 'POST' });
  if (!response.ok && response.status !== 401) throw new Error('Sign out failed.');
  sessionStorage.clear();
  window.location.replace('/login');
}
