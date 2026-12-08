"use client";

import { useRef, useState } from "react";
import { GearSix, X } from "@phosphor-icons/react";
import { authFetch } from "@/lib/auth";

type Provider = "openai" | "vertex";
type Config = {
  llm_provider: Provider; llm_base_url: string; llm_model: string;
  llm_temperature: number; enable_classifier: boolean; classifier_model: string;
  classifier_base_url: string; has_api_key: boolean;
};
const base = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export function ModelConfigButton() {
  const dialog = useRef<HTMLDialogElement>(null);
  const localDraft = useRef<Config | null>(null);
  const [config, setConfig] = useState<Config | null>(null);
  const [savedProvider, setSavedProvider] = useState<Provider>("openai");
  const [key, setKey] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const fieldClass = "mt-1 w-full rounded-lg border border-troy-muted/25 bg-troy-navy p-2.5 text-troy-text focus:outline-troy-peach";
  const retainsKey = config?.llm_provider === savedProvider && config?.has_api_key;

  function changeProvider(provider: Provider) {
    if (!config || provider === config.llm_provider) return;
    setKey(""); setMessage("");
    if (provider === "vertex") {
      localDraft.current = config;
      setConfig({ ...config, llm_provider: provider, llm_model: "gemini-3.5-flash", enable_classifier: false, classifier_model: "gemini-3.5-flash", classifier_base_url: "" });
    } else {
      setConfig(localDraft.current || { ...config, llm_provider: provider, llm_base_url: "http://host.docker.internal:1234/v1", llm_model: "", enable_classifier: false, classifier_model: "", classifier_base_url: "" });
    }
  }

  async function action(save: boolean) {
    if (!config) return;
    setBusy(true); setMessage("");
    try {
      const response = await authFetch(`${base}/api/model-config${save ? "" : "/test"}`, {
        method: save ? "PUT" : "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...config, llm_api_key: key.trim() || null }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Check the form values.");
      if (save) {
        setConfig(data); setSavedProvider(data.llm_provider); setKey("");
        setMessage("Saved. New model calls use these settings immediately.");
      } else {
        setMessage(data.message || (data.model_available ? "Connected. Your model is listed by the server." : `Connected, but that model is not listed. Available: ${data.models.join(", ") || "none"}`));
      }
    } catch (error) { setMessage(error instanceof Error ? error.message : "Request failed."); }
    finally { setBusy(false); }
  }

  return <>
    <button type="button" title="Model configuration" aria-label="Model configuration" onClick={async () => {
      setConfig(null); setKey(""); setMessage(""); localDraft.current = null; dialog.current?.showModal();
      try {
        const response = await authFetch(`${base}/api/model-config`);
        if (!response.ok) throw new Error("Unable to load model settings.");
        const data = await response.json();
        const provider = data.llm_provider || "openai";
        setConfig({ ...data, llm_provider: provider }); setSavedProvider(provider);
      } catch (error) { setMessage(error instanceof Error ? error.message : "Unable to load settings."); }
    }} className="inline-flex h-8 w-8 items-center justify-center rounded-full text-troy-muted hover:bg-troy-peach hover:text-troy-navy focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-troy-peach transition-colors"><GearSix size={19} /></button>
    <dialog ref={dialog} aria-labelledby="model-config-title" className="m-auto max-h-[90dvh] w-[min(560px,95vw)] overflow-y-auto rounded-2xl border border-troy-muted/20 bg-troy-navy p-6 text-troy-text shadow-2xl backdrop:bg-black/70">
      <div className="mb-5 flex items-center justify-between gap-4">
        <h2 id="model-config-title" className="text-xl font-medium">Model configuration</h2>
        <button type="button" aria-label="Close model configuration" onClick={() => dialog.current?.close()} className="inline-flex h-8 w-8 items-center justify-center rounded-full hover:bg-troy-peach hover:text-troy-navy"><X size={18} /></button>
      </div>
      {config && <form onSubmit={event => { event.preventDefault(); action(true); }}>
        <fieldset disabled={busy} className="space-y-4 text-sm disabled:opacity-70">
          <label className="block">Provider
            <select value={config.llm_provider} onChange={event => changeProvider(event.target.value as Provider)} className={fieldClass}>
              <option value="openai">OpenAI-compatible / Local server</option>
              <option value="vertex">Google Vertex AI (API key)</option>
            </select>
          </label>
          <p className="text-troy-muted">{config.llm_provider === "vertex"
            ? "Use your Google Cloud API key. Your project is identified by the key; no hourly access token is needed."
            : "For a model server on this computer, use host.docker.internal in the URL."}</p>
          {config.llm_provider === "openai" && <label className="block">API base URL<input required type="url" value={config.llm_base_url} onChange={event => setConfig({ ...config, llm_base_url: event.target.value })} className={fieldClass} /></label>}
          <label className="block">{config.llm_provider === "vertex" ? "Gemini model" : "Model name"}
            <input required list={config.llm_provider === "vertex" ? "vertex-models" : undefined} value={config.llm_model} onChange={event => setConfig({ ...config, llm_model: event.target.value })} placeholder={config.llm_provider === "vertex" ? "gemini-3.5-flash" : "Model ID from your server"} className={fieldClass} />
          </label>
          <datalist id="vertex-models"><option value="gemini-3.5-flash" /><option value="gemini-3.8-flash" /></datalist>
          <label className="block">{config.llm_provider === "vertex" ? "Google Cloud API key" : "API key"}
            <input required={config.llm_provider === "vertex" && !retainsKey} type="password" autoComplete="new-password" value={key} onChange={event => setKey(event.target.value)} placeholder={retainsKey ? "Saved key retained when left blank" : config.llm_provider === "vertex" ? "Paste API key 1 from Google Cloud" : "API key (or not-needed for a local server)"} className={fieldClass} />
          </label>
          {config.llm_provider !== savedProvider && <p className="text-xs text-troy-muted">Enter this provider?s API key before testing or saving.</p>}
          <label className="block">Temperature<input required type="number" min="0" max="2" step="0.1" value={config.llm_temperature} onChange={event => setConfig({ ...config, llm_temperature: Number(event.target.value) })} className={fieldClass} /></label>
          <label className="flex items-center gap-2"><input type="checkbox" checked={config.enable_classifier} onChange={event => setConfig({ ...config, enable_classifier: event.target.checked })} />Use a separate category classifier</label>
          {config.enable_classifier && <>
            <label className="block">{config.llm_provider === "vertex" ? "Gemini classifier model" : "Classifier model"}<input required value={config.classifier_model} onChange={event => setConfig({ ...config, classifier_model: event.target.value })} className={fieldClass} /></label>
            {config.llm_provider === "openai" && <label className="block">Classifier API URL<input type="url" placeholder="Leave blank to use the main API URL" value={config.classifier_base_url} onChange={event => setConfig({ ...config, classifier_base_url: event.target.value })} className={fieldClass} /></label>}
          </>}
          {config.llm_provider === "vertex" && <p className="text-xs text-troy-muted">Test connection sends a short request to verify your key and selected model.</p>}
          <div className="flex gap-3 pt-2">
            <button type="button" onClick={() => action(false)} className="rounded-lg border border-troy-muted/25 p-3 disabled:opacity-50">Test connection</button>
            <button type="submit" className="rounded-lg bg-troy-peach p-3 text-troy-navy disabled:opacity-50">{busy ? "Working?" : "Save configuration"}</button>
          </div>
        </fieldset>
      </form>}
      {message && <p role="status" className="mt-4 text-sm text-troy-muted">{message}</p>}
    </dialog>
  </>;
}
