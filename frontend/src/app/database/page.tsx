"use client";
import { authFetch } from "@/lib/auth";
import { useEffect, useState } from 'react';
import { CrmUser, CrmDomainRecords, fetchCrmUsers, fetchCrmRecords, invalidateApiCache } from '@/lib/api';
import { SilkWaveBackground } from '@/components/SilkWaveBackground';
import { LoadingProgress } from '@/components/LoadingProgress';
export default function DatabasePage() {
  const [users, setUsers] = useState<CrmUser[]>([]);
  const [records, setRecords] = useState<CrmDomainRecords>({});
  const [selected, setSelected] = useState('');
  const [query, setQuery] = useState('');
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  async function load(fresh = false) {
    setLoading(true);
    try {
      const [u, r] = await Promise.all([fetchCrmUsers({ fresh }), fetchCrmRecords({ fresh })]); setUsers(u.users); setRecords(r);
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => { load().catch(e => setMessage(e.message)); }, []);
  const customer = users.find(u => u.id === selected);
  return <main className="relative min-h-dvh p-6 pb-20 text-troy-text"><SilkWaveBackground />
    <div className="relative mx-auto max-w-7xl space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4"><div><p className="text-troy-peach">Troy / Administrator</p><h1 className="text-3xl font-medium">Customer database</h1><p className="mt-2 text-sm text-troy-muted">Browse live CRM records and edit customer details.</p></div><a href="/support" className="text-troy-peach">Support Desk →</a></header>
      <input aria-label="Search customers" placeholder="Search by name or email" value={query} onChange={e => setQuery(e.target.value)} className="w-full rounded-xl bg-troy-navy/95 p-4" />
      <div className="grid gap-6 md:grid-cols-[300px_1fr]">
        <aside className="max-h-[75vh] overflow-auto rounded-2xl bg-troy-navy/95 p-3 space-y-1">
          {loading && !users.length ? (
            <LoadingProgress label="Loading CRM database…" compact className="py-6" />
          ) : (
            <>
              {users.filter(u => `${u.name} ${u.email}`.toLowerCase().includes(query.toLowerCase())).map(u => <button key={u.id} onClick={() => { setSelected(u.id); setName(u.name); setPhone(u.phone || ''); setMessage(''); }} className={`w-full rounded-xl p-3 text-left ${selected === u.id ? 'bg-troy-peach text-troy-navy' : 'hover:bg-white/10'}`}><span className="block font-medium">{u.name}</span><span className="text-xs opacity-75">{u.email}</span></button>)}
              {!users.length && <p className="p-3 text-troy-muted">No customers loaded.</p>}
            </>
          )}
        </aside>
        <section className="min-w-0 rounded-2xl bg-troy-navy/95 p-6 space-y-6">
          {!customer ? <p className="text-troy-muted">Select a customer to inspect their records.</p> : <>
            <div><h2 className="text-xl">{customer.name}</h2><p className="text-sm text-troy-muted">{customer.email} · {customer.id} · {customer.status}</p></div>
            <form className="flex flex-wrap items-end gap-3" onSubmit={async e => {
              e.preventDefault(); setBusy(true); setMessage('');
              try { const r = await authFetch(`${(process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000').trim().replace(/\/+$/, "")}/api/database/customers/${customer.id}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name, phone: phone || null }) }); if (!r.ok) throw new Error((await r.json()).detail); invalidateApiCache(); await load(true); setMessage('Saved to PostgreSQL.'); } catch(e) { setMessage(e instanceof Error ? e.message : 'Save failed.'); } finally { setBusy(false); }
            }}>
              <label className="text-sm text-troy-muted">Name<input required maxLength={120} value={name} onChange={e => setName(e.target.value)} className="mt-1 block rounded-lg bg-white/5 p-2 text-troy-text" /></label>
              <label className="text-sm text-troy-muted">Phone<input maxLength={40} value={phone} onChange={e => setPhone(e.target.value)} className="mt-1 block rounded-lg bg-white/5 p-2 text-troy-text" /></label>
              <button disabled={busy} className="rounded-lg bg-troy-peach p-2 text-troy-navy disabled:opacity-50">{busy ? 'Saving…' : 'Save details'}</button>
            </form>
            {Object.entries({ account: [customer], ...records }).map(([table, rows]) => {
              const visible = rows.filter(row => table === 'account' || table === 'products' || ("user_id" in row && row.user_id === customer.id));
              return <details key={table} className="rounded-lg border border-troy-muted/15 p-3"><summary className="cursor-pointer capitalize">{table} <span className="text-troy-muted">({visible.length})</span></summary><div className="mt-3 overflow-x-auto">{visible.length ? <table className="w-full text-left text-xs"><thead><tr>{Object.keys(visible[0]).map(k => <th key={k} className="border-b border-white/10 p-2 font-medium text-troy-peach">{k}</th>)}</tr></thead><tbody>{visible.map((row, i) => <tr key={i}>{Object.values(row).map((v, j) => <td key={j} className="max-w-xs border-b border-white/5 p-2 break-words">{typeof v === 'object' ? JSON.stringify(v) : String(v ?? '—')}</td>)}</tr>)}</tbody></table> : <p className="text-troy-muted">No records.</p>}</div></details>;
            })}
          </>}
          {message && <p role="status" className="text-sm text-troy-peach">{message}</p>}
        </section>
      </div>
    </div>
  </main>;
}
