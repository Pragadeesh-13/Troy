"use client";
import { useRef, useState } from 'react';
import { GearSix } from '@phosphor-icons/react';
import { authFetch } from '@/lib/auth';
type Config = { llm_base_url: string; llm_model: string; llm_temperature: number; enable_classifier: boolean; classifier_model: string; classifier_base_url: string; has_api_key: boolean };
const base = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
export function ModelConfigButton() {
  const dialog = useRef<HTMLDialogElement>(null);
  const [config, setConfig] = useState<Config | null>(null);
  const [key, setKey] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const fieldClass = 'mt-1 w-full rounded-lg border border-troy-muted/25 bg-troy-navy p-2.5 text-troy-text';
  async function action(save: boolean) {
    if (!config) return;
    setBusy(true); setMessage('');
    try {
      const response = await authFetch(`${base}/api/model-config${save ? '' : '/test'}`, { method: save ? 'PUT' : 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...config, llm_api_key: key || null }) });
      const data = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Check the form values.');
      if (save) { setConfig(data); setKey(''); setMessage('Saved. New model calls use these settings immediately.'); }
      else setMessage(data.model_available ? 'Connected. Your model is listed by the server.' : `Connected, but that model is not listed. Available: ${data.models.join(', ') || 'none'}`);
    } catch(e) { setMessage(e instanceof Error ? e.message : 'Request failed.'); }
    finally { setBusy(false); }
  }
  return <>
    <button type="button" title="Model configuration" aria-label="Model configuration" onClick={async () => {
      setConfig(null); setKey(''); setMessage(''); dialog.current?.showModal();
      try { const r = await authFetch(`${base}/api/model-config`); if (!r.ok) throw new Error('Unable to load model settings.'); setConfig(await r.json()); } catch(e) { setMessage(e instanceof Error ? e.message : 'Unable to load settings.'); }
    }} className="inline-flex h-8 w-8 items-center justify-center rounded-full text-troy-muted hover:bg-troy-peach hover:text-black focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-troy-peach transition-colors"><GearSix size={19} /></button>
    <dialog ref={dialog} aria-labelledby="model-config-title" className="m-auto max-h-[90dvh] w-[min(560px,95vw)] overflow-y-auto rounded-2xl border border-troy-muted/20 bg-troy-navy p-6 text-troy-text shadow-2xl backdrop:bg-black/70">
      <div className="mb-5 flex items-center justify-between gap-4"><h2 id="model-config-title" className="text-xl font-medium">Model configuration</h2><button type="button" aria-label="Close model configuration" className="inline-flex h-8 w-8 items-center justify-center rounded-full hover:bg-troy-peach hover:text-black focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-troy-peach transition-colors" onClick={() => dialog.current?.close()}>✕</button></div>
      <p className="mb-5 text-sm text-troy-muted">Connect an OpenAI-compatible model server. For a server on this computer, use host.docker.internal in the URL.</p>
      {config && <form className="space-y-4 text-sm" onSubmit={e => { e.preventDefault(); action(true); }}>
        <label className="block">API base URL<input required type="url" placeholder="http://host.docker.internal:11434/v1" value={config.llm_base_url} onChange={e => setConfig({ ...config, llm_base_url: e.target.value })} className={fieldClass} /></label>
        <label className="block">Model name<input required value={config.llm_model} onChange={e => setConfig({ ...config, llm_model: e.target.value })} className={fieldClass} /></label>
        <label className="block">API key<input type="password" autoComplete="new-password" value={key} onChange={e => setKey(e.target.value)} placeholder={config.has_api_key ? 'Saved key retained when left blank' : 'Optional for local servers'} className={fieldClass} /></label>
        <label className="block">Temperature<input required type="number" min="0" max="2" step="0.1" value={config.llm_temperature} onChange={e => setConfig({ ...config, llm_temperature: Number(e.target.value) })} className={fieldClass} /></label>
        <label className="flex items-center gap-2"><input type="checkbox" checked={config.enable_classifier} onChange={e => setConfig({ ...config, enable_classifier: e.target.checked })} />Use a separate category classifier</label>
        {config.enable_classifier && <>
          <label className="block">Classifier model<input required value={config.classifier_model} onChange={e => setConfig({ ...config, classifier_model: e.target.value })} className={fieldClass} /></label>
          <label className="block">Classifier API URL<input type="url" placeholder="Leave blank to use the main API URL" value={config.classifier_base_url} onChange={e => setConfig({ ...config, classifier_base_url: e.target.value })} className={fieldClass} /></label>
        </>}
        <div className="flex gap-3 pt-2"><button disabled={busy} type="button" onClick={() => action(false)} className="rounded-lg border border-troy-muted/25 p-3 disabled:opacity-50">Test connection</button><button disabled={busy} className="rounded-lg bg-troy-peach p-3 text-troy-navy disabled:opacity-50">{busy ? 'Working…' : 'Save configuration'}</button></div>
      </form>}
      {message && <p role="status" className="mt-4 text-sm text-troy-muted">{message}</p>}
    </dialog>
  </>;
}
