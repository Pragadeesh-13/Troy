"use client";
import { createContext, useContext, useEffect, useState } from 'react';
import { authFetch, saveToken } from "@/lib/auth";
export { signOut } from "@/lib/auth";
import { ModelConfigButton } from "./ModelConfigButton";
import { usePathname } from 'next/navigation';

export type SessionUser = { email: string; customer_id: string | null; name: string; role: string };
const Session = createContext<SessionUser | null>(null);
export const useSession = () => useContext(Session);
const base = (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000').trim().replace(/\/+$/, "");

export function AuthGate({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const [user, setUser] = useState<SessionUser | null>(null);
  const [ready, setReady] = useState(false);
  const [waking, setWaking] = useState(false);
  const [progress, setProgress] = useState(12);
  const [error, setError] = useState("");
  const isLoginRoute = path === '/login' || path === '/support/login' || path === '/admin/login';
  const isDemoLauncher = path === '/demo';

  useEffect(() => {
    if (isDemoLauncher) {
      setReady(true);
      return;
    }
    if (isLoginRoute) {
      const target = path === '/support/login' ? '/support' : path === '/admin/login' ? '/database' : '/';
      window.location.replace(target);
      return;
    }

    let cancelled = false;
    setReady(false);
    setWaking(false);
    setProgress(12);
    setError("");
    const wakeTimer = setTimeout(() => {
      if (!cancelled) setWaking(true);
    }, 2500);
    const progressTimer = setInterval(() => {
      if (cancelled) return;
      setProgress(prev => {
        if (prev >= 94) return prev;
        const step = prev < 50 ? 11 : prev < 78 ? 5 : 1.5;
        return Math.min(94, Math.round(prev + step));
      });
    }, 260);

    const portal: 'customer' | 'support' | 'admin' =
      path.startsWith('/support') ? 'support' : path.startsWith('/database') ? 'admin' : 'customer';

    async function ensureSession() {
      try {
        const r = await authFetch(`${base}/api/auth/me`);
        if (r.ok) {
          const u: SessionUser = await r.json();
          if (cancelled) return;
          const roleOk =
            (portal === 'admin' && u.role === 'admin') ||
            (portal === 'support' && u.role !== 'customer') ||
            (portal === 'customer' && u.role === 'customer');
          if (roleOk) {
            setUser(u);
            setReady(true);
            return;
          }
        }
      } catch {
        // Fall through to automatic demo sign-in.
      }

      let lastErr: unknown = null;
      for (let attempt = 0; attempt < 4 && !cancelled; attempt++) {
        try {
          let customerId: string | undefined;
          if (portal === 'customer') {
            const accountsRes = await fetch(`${base}/api/auth/demo-accounts`, { credentials: 'omit' });
            const accountsData = accountsRes.ok ? await accountsRes.json() : { customers: [] };
            customerId = accountsData.customers?.[0]?.customer_id || 'usr_001';
          }
          const demoRes = await fetch(`${base}/api/auth/demo`, {
            method: 'POST',
            credentials: 'omit',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ portal, customer_id: customerId }),
          });
          if (!demoRes.ok) {
            throw new Error((await demoRes.json().catch(() => ({}))).detail || 'Unable to connect to Troy backend.');
          }
          const demoData = await demoRes.json();
          saveToken(demoData.token);
          if (!cancelled) {
            setUser({
              email: demoData.email,
              customer_id: demoData.customer_id ?? null,
              name: demoData.name,
              role: demoData.role,
            });
            setReady(true);
          }
          return;
        } catch (err) {
          lastErr = err;
          if (attempt < 3 && !cancelled) {
            setWaking(true);
            await new Promise(resolve => setTimeout(resolve, 2500));
          }
        }
      }
      if (!cancelled) {
        setError(lastErr instanceof Error ? lastErr.message : 'Unable to reach Troy backend.');
        setReady(true);
      }
    }

    ensureSession().finally(() => {
      clearTimeout(wakeTimer);
      clearInterval(progressTimer);
      if (!cancelled) setProgress(100);
    });
    return () => { cancelled = true; clearTimeout(wakeTimer); clearInterval(progressTimer); };
  }, [path, isLoginRoute, isDemoLauncher]);

  if (isDemoLauncher) return <>{children}</>;
  if (!ready || (!user && !error)) {
    return (
      <div className="min-h-dvh flex flex-col items-center justify-center bg-troy-navy p-6">
        <div className="w-full max-w-xs space-y-2.5">
          <div className="flex items-center justify-between text-xs">
            <span className="text-troy-muted">
              {waking ? "Waking up Troy backend…" : "Loading Troy"}
            </span>
            <span className="font-medium text-troy-peach tabular-nums">{progress}%</span>
          </div>
          <div
            role="progressbar"
            aria-valuenow={progress}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label="Loading Troy"
            className="h-1.5 w-full overflow-hidden rounded-full bg-white/[0.1]"
          >
            <div
              className="h-full rounded-full bg-troy-peach transition-all duration-300 ease-out"
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>
      </div>
    );
  }
  if (error || !user) {
    return (
      <div className="min-h-dvh flex flex-col items-center justify-center gap-3 bg-troy-navy text-troy-muted text-sm p-6 text-center">
        <p className="text-rose-300">{error || "Unable to load session."}</p>
        <button
          type="button"
          onClick={() => window.location.reload()}
          className="rounded-lg bg-troy-peach px-4 py-2 text-xs font-semibold text-troy-navy hover:bg-[#ffd5be]"
        >
          Retry
        </button>
      </div>
    );
  }
  return <Session.Provider value={user}>
    {user.role === 'admin' && !path.startsWith('/support') && <div className="fixed bottom-2 right-3 z-50 flex items-center gap-3 rounded-lg bg-troy-navy/95 border border-white/[0.1] px-3 py-2 text-xs text-troy-muted">
      <span>{user.name}</span>
      <ModelConfigButton />
      <a href="/demo" className="hover:text-troy-peach">Split view</a>
      <a href="/" className="hover:text-troy-peach">Customer</a>
      <a href="/support" className="hover:text-troy-peach">Support</a>
    </div>}{children}
  </Session.Provider>;
}
