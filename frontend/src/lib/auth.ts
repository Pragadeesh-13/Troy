import { invalidateApiCache } from '@/lib/api-cache';

const base = (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000').trim().replace(/\/+$/, "");

export interface ByokConfig {
  llm_provider: 'openai' | 'vertex';
  llm_base_url: string;
  llm_model: string;
  llm_api_key: string;
  llm_temperature: number;
}

const BYOK_KEY = 'troy_byok_config';

function tokenKey(): string {
  if (typeof window !== 'undefined' && window.name && window.name.startsWith('troy_demo_')) {
    return `troy_token_${window.name}`;
  }
  return 'troy_token';
}

export function getByokConfig(): ByokConfig | null {
  if (typeof window === 'undefined') return null;
  try {
    const raw = sessionStorage.getItem(BYOK_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === 'object' ? (parsed as ByokConfig) : null;
  } catch {
    return null;
  }
}

export function saveByokConfig(cfg: ByokConfig) {
  if (typeof window !== 'undefined') {
    sessionStorage.setItem(BYOK_KEY, JSON.stringify(cfg));
  }
}

export function clearByokConfig() {
  if (typeof window !== 'undefined') {
    sessionStorage.removeItem(BYOK_KEY);
  }
}

export function authFetch(input: RequestInfo | URL, init: RequestInit = {}) {
  const headers = new Headers(init.headers);
  const token = typeof window !== 'undefined' ? sessionStorage.getItem(tokenKey()) : null;
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const byok = getByokConfig();
  if (byok && byok.llm_model) {
    headers.set('X-Troy-LLM-Provider', byok.llm_provider);
    headers.set('X-Troy-LLM-Model', byok.llm_model);
    if (byok.llm_api_key) headers.set('X-Troy-LLM-Api-Key', byok.llm_api_key);
    if (byok.llm_provider === 'openai' && byok.llm_base_url) {
      headers.set('X-Troy-LLM-Base-Url', byok.llm_base_url);
    }
    if (typeof byok.llm_temperature === 'number') {
      headers.set('X-Troy-LLM-Temperature', String(byok.llm_temperature));
    }
  }
  return fetch(input, { ...init, headers, credentials: 'omit' });
}

export function saveToken(token: string) {
  invalidateApiCache();
  sessionStorage.setItem(tokenKey(), token);
}

export async function signOut() {
  const response = await authFetch(`${base}/api/auth/logout`, { method: 'POST' });
  if (!response.ok && response.status !== 401) throw new Error('Sign out failed.');
  sessionStorage.removeItem(tokenKey());
  invalidateApiCache();
  window.location.replace('/login');
}
