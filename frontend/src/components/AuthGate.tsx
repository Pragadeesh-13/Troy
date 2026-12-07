"use client";
import { createContext, useContext, useEffect, useState } from 'react';
import { authFetch, signOut } from "@/lib/auth";
export { signOut } from "@/lib/auth";
import { ModelConfigButton } from "./ModelConfigButton";
import { usePathname } from 'next/navigation';
export type SessionUser = { email: string; customer_id: string | null; name: string; role: string };
const Session = createContext<SessionUser | null>(null);
export const useSession = () => useContext(Session);
const base = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
export function AuthGate({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const [user, setUser] = useState<SessionUser | null>(null);
  const [ready, setReady] = useState(false);
  const login = path === '/login' || path === '/support/login' || path === '/admin/login';
  useEffect(() => {
    let cancelled = false;
    setReady(false);
    const portal = path.startsWith('/support') ? 'support' : path.startsWith('/database') ? 'admin' : 'customer';
    authFetch(`${base}/api/auth/me`).then(async r => {
      if (!r.ok) throw new Error();
      const u: SessionUser = await r.json();
      if (cancelled) return;
      if (login) {
        window.location.replace(u.role === 'admin' ? '/database' : u.role === 'support' ? '/support' : '/');
        return;
      }
      if (portal === 'admin' && u.role !== 'admin' || portal === 'support' && u.role === 'customer' || portal === 'customer' && u.role !== 'customer') throw new Error();
      if (!cancelled) { setUser(u); setReady(true); }
    }).catch(() => {
      if (cancelled) return;
      if (login) { setUser(null); setReady(true); }
      else window.location.replace(portal === 'customer' ? '/login' : `/${portal}/login`);
    });
    return () => { cancelled = true; };
  }, [path, login]);
  if (login && ready && !user) return children;
  if (!ready || !user) return <div className="m-auto text-troy-muted">Checking your session…</div>;
  return <Session.Provider value={user}>
    {user.role === 'admin' && !path.startsWith('/support') && <div className="fixed bottom-2 right-3 z-50 flex gap-3 rounded-lg bg-troy-navy/95 px-3 py-2 text-xs text-troy-muted">
      <span>{user.name}</span>
      <ModelConfigButton />
      {user.role === 'admin' && <a href="/database">Customer database</a>}
      <button onClick={() => signOut()}>Sign out</button>
    </div>}{children}
  </Session.Provider>;
}
