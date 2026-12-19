"use client";
import { saveToken } from '@/lib/auth';
import { useEffect, useState } from 'react';
import { SilkWaveBackground } from './SilkWaveBackground';
export function LoginPage({ portal }: { portal: 'customer' | 'support' | 'admin' }) {
  const [customers, setCustomers] = useState<{ customer_id: string; name: string }[]>([]);
  const [customerId, setCustomerId] = useState('');
  const [demoEnabled, setDemoEnabled] = useState(false);
  const base = (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000').trim().replace(/\/+$/, "");
  useEffect(() => {
    fetch(`${base}/api/auth/demo-accounts`, { credentials: 'omit' }).then(async r => {
      if (!r.ok) return;
      const data = await r.json(); setCustomers(data.customers); setCustomerId(data.customers[0]?.customer_id || ''); setDemoEnabled(true);
    }).catch(() => {});
  }, [base]);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  return <main className="relative min-h-dvh flex items-center justify-center p-6"><SilkWaveBackground />
    <form className="relative w-full max-w-sm space-y-5 rounded-3xl bg-troy-navy/95 p-8 shadow-2xl" onSubmit={async e => {
      e.preventDefault(); setBusy(true); setError('');
      try {
        const r = await fetch(`${(process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000').trim().replace(/\/+$/, "")}/api/auth/login`, { method: 'POST', credentials: 'omit', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password, portal }) });
        if (!r.ok) throw new Error((await r.json()).detail || 'Unable to sign in.');
        saveToken((await r.json()).token);
        window.location.assign(portal === 'customer' ? '/' : portal === 'support' ? '/support' : '/database');
      } catch (e) { setError(e instanceof Error ? e.message : 'Unable to sign in.'); setBusy(false); }
    }}>
      <a href="/login" className="text-troy-peach text-xl font-semibold">Troy.</a>
      <h1 className="text-2xl text-troy-text">{portal === 'customer' ? 'Customer' : portal === 'support' ? 'Support team' : 'Administrator'} sign in</h1>
      <label className="block text-sm text-troy-muted">Email<input required type="email" autoComplete="username" value={email} onChange={e => setEmail(e.target.value)} className="mt-2 w-full rounded-lg border border-troy-muted/25 bg-transparent p-3 text-troy-text" /></label>
      <label className="block text-sm text-troy-muted">Password<input required type="password" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} className="mt-2 w-full rounded-lg border border-troy-muted/25 bg-transparent p-3 text-troy-text" /></label>
      {error && <p role="alert" className="text-sm text-rose-300">{error}</p>}
      <button disabled={busy} className="w-full rounded-lg bg-troy-peach p-3 font-medium text-troy-navy disabled:opacity-50">{busy ? 'Signing in…' : 'Sign in'}</button>
      {demoEnabled && <div className="space-y-3 border-t border-troy-muted/20 pt-4">
        <a href="/demo" className="block w-full text-center rounded-lg bg-[#39FF88] p-3 text-sm font-bold text-[#062012] hover:bg-[#52FF96] transition">
          Launch Split-Screen Demo (Customer + Support)
        </a>
        {portal === 'customer' && <label className="block text-sm text-troy-muted">Demo customer<select value={customerId} onChange={e => setCustomerId(e.target.value)} className="mt-2 w-full rounded-lg bg-troy-navy p-3 text-troy-text">{customers.map(c => <option key={c.customer_id} value={c.customer_id}>{c.name}</option>)}</select></label>}
        <button type="button" disabled={busy || (portal === 'customer' && !customerId)} className="w-full rounded-lg border border-troy-peach/50 p-3 text-troy-peach disabled:opacity-50" onClick={async () => {
          setBusy(true); setError('');
          try {
            const r = await fetch(`${base}/api/auth/demo`, { method: 'POST', credentials: 'omit', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ portal, customer_id: customerId }) });
            if (!r.ok) throw new Error((await r.json()).detail || 'Demo sign-in failed.');
            saveToken((await r.json()).token);
            window.location.assign(portal === 'customer' ? '/' : portal === 'support' ? '/support' : '/database');
          } catch(e) { setError(e instanceof Error ? e.message : 'Demo sign-in failed.'); setBusy(false); }
        }}>Sign in with demo account</button>
      </div>}
      <nav className="flex flex-wrap gap-4 text-xs text-troy-muted"><a href="/login">Customer</a><a href="/support/login">Support team</a><a href="/admin/login">Administrator</a></nav>
    </form></main>;
}
