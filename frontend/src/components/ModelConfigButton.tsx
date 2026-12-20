"use client";

import { useRef, useState } from "react";
import { GearSix, X } from "@phosphor-icons/react";
import { authFetch, clearByokConfig, getByokConfig, saveByokConfig } from "@/lib/auth";
import { useSession } from "./AuthGate";
import { LoadingProgress } from "./LoadingProgress";

type Provider = "openai" | "vertex";
type Config = {
  llm_provider: Provider; llm_base_url: string; llm_model: string;
  llm_temperature: number; enable_classifier: boolean; classifier_model: string;
  classifier_base_url: string; has_api_key: boolean; server_config_locked?: boolean;
};
const base = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").trim().replace(/\/+$/, "");

export function ModelConfigButton() {
  const session = useSession();
  const dialog = useRef<HTMLDialogElement>(null);
  const localDraft = useRef<Config | null>(null);
  const [config, setConfig] = useState<Config | null>(null);
  const [savedProvider, setSavedProvider] = useState<Provider>("openai");
  const [usingByok, setUsingByok] = useState(false);
  const [key, setKey] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const fieldClass = "mt-1 w-full rounded-lg border border-troy-muted/25 bg-troy-navy p-2.5 text-troy-text focus:outline-troy-peach";
  const isPersonalByok = Boolean(config?.server_config_locked && session?.role !== "admin");
  const retainsKey = !isPersonalByok && config?.llm_provider === savedProvider && config?.has_api_key;

  function changeProvider(provider: Provider) {
    if (!config || provider === config.llm_provider) return;
    setKey(""); setMessage("");
    if (provider === "vertex") {
      localDraft.current = config;
      setConfig({ ...config, llm_provider: provider, llm_model: "gemini-3.5-flash", enable_classifier: false, classifier_model: "gemini-3.5-flash", classifier_base_url: "" });
    } else {
      setConfig(localDraft.current || { ...config, llm_provider: provider, llm_base_url: "https://openrouter.ai/api/v1", llm_model: "", enable_classifier: false, classifier_model: "", classifier_base_url: "" });
    }
  }

  async function action(save: boolean) {
    if (!config) return;
    setBusy(true); setMessage("");
    try {
      if (save && isPersonalByok) {
        const trimmedKey = key.trim();
        if (config.llm_provider === "vertex" && !trimmedKey) {
          throw new Error("Enter your Google Cloud API key for Vertex AI.");
        }
        saveByokConfig({
          llm_provider: config.llm_provider,
          llm_base_url: config.llm_base_url.trim(),
          llm_model: config.llm_model.trim(),
          llm_api_key: trimmedKey || "not-needed",
          llm_temperature: config.llm_temperature,
        });
        setUsingByok(true);
        setMessage("Saved to your browser session (BYOK). Only your requests use these settings.");
        return;
      }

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

  const [loadingConfig, setLoadingConfig] = useState(false);

  return <>
    <button type="button" title={usingByok ? "Model configuration (Personal BYOK active)" : "Model configuration"} aria-label="Model configuration" onClick={async () => {
      setMessage(""); localDraft.current = null; dialog.current?.showModal();
      const existingByok = getByokConfig();
      if (existingByok) {
        setUsingByok(true);
        setConfig(prev => ({
          llm_provider: existingByok.llm_provider,
          llm_base_url: existingByok.llm_base_url || prev?.llm_base_url || "https://openrouter.ai/api/v1",
          llm_model: existingByok.llm_model,
          llm_temperature: existingByok.llm_temperature,
          enable_classifier: prev?.enable_classifier ?? false,
          classifier_model: prev?.classifier_model ?? "",
          classifier_base_url: prev?.classifier_base_url ?? "",
          has_api_key: prev?.has_api_key ?? false,
          server_config_locked: prev?.server_config_locked,
        }));
        setSavedProvider(existingByok.llm_provider);
        setKey(existingByok.llm_api_key === "not-needed" ? "" : existingByok.llm_api_key);
      }
      if (!config && !existingByok) setLoadingConfig(true);
      try {
        const response = await authFetch(`${base}/api/model-config`);
        if (!response.ok) {
          const errBody = await response.json().catch(() => null);
          throw new Error(typeof errBody?.detail === "string" ? errBody.detail : "Unable to load model settings.");
        }
        const data = await response.json();
        const latestByok = getByokConfig();
        setUsingByok(Boolean(latestByok));
        if (latestByok) {
          setConfig({
            ...data,
            llm_provider: latestByok.llm_provider,
            llm_base_url: latestByok.llm_base_url || data.llm_base_url,
            llm_model: latestByok.llm_model,
            llm_temperature: latestByok.llm_temperature,
          });
          setSavedProvider(latestByok.llm_provider);
          setKey(latestByok.llm_api_key === "not-needed" ? "" : latestByok.llm_api_key);
        } else {
          const provider = data.llm_provider || "openai";
          setConfig({ ...data, llm_provider: provider }); setSavedProvider(provider); setKey("");
        }
      } catch (error) { setMessage(error instanceof Error ? error.message : "Unable to load settings."); }
      finally { setLoadingConfig(false); }
    }} className={`inline-flex h-8 w-8 items-center justify-center rounded-full hover:bg-troy-peach hover:text-troy-navy focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-troy-peach transition-colors ${usingByok ? "text-troy-peach" : "text-troy-muted"}`}><GearSix size={19} /></button>
    <dialog ref={dialog} aria-labelledby="model-config-title" className="m-auto max-h-[90dvh] w-[min(560px,95vw)] overflow-y-auto rounded-2xl border border-troy-muted/20 bg-troy-navy p-6 text-troy-text shadow-2xl backdrop:bg-black/70">
      <div className="mb-4 flex items-center justify-between gap-4">
        <div>
          <h2 id="model-config-title" className="text-xl font-medium">Model configuration</h2>
          {isPersonalByok && (
            <p className="text-xs text-troy-peach mt-0.5">Personal BYOK mode — stored only in your browser session, never shared.</p>
          )}
        </div>
        <button type="button" aria-label="Close model configuration" onClick={() => dialog.current?.close()} className="inline-flex h-8 w-8 items-center justify-center rounded-full hover:bg-troy-peach hover:text-troy-navy"><X size={18} /></button>
      </div>
      {loadingConfig && !config && (
        <LoadingProgress label="Loading model configuration…" compact />
      )}
      {config && <form onSubmit={event => { event.preventDefault(); action(true); }}>
        <fieldset disabled={busy} className="space-y-4 text-sm disabled:opacity-70">
          <label className="block">Provider
            <select value={config.llm_provider} onChange={event => changeProvider(event.target.value as Provider)} className={fieldClass}>
              <option value="openai">OpenAI-compatible / Tunnel / Local server</option>
              <option value="vertex">Google Vertex AI (API key)</option>
            </select>
          </label>
          <p className="text-xs text-troy-muted">{config.llm_provider === "vertex"
            ? "Use your Google Cloud API key. Your project is identified by the key; no hourly access token is needed."
            : "Works with OpenRouter, Groq, OpenAI, or a local model exposed via Cloudflare Tunnel / ngrok (e.g. https://<tunnel>.trycloudflare.com/v1)."}</p>
          {config.llm_provider === "openai" && <label className="block">API base URL<input required type="url" value={config.llm_base_url} onChange={event => setConfig({ ...config, llm_base_url: event.target.value })} className={fieldClass} /></label>}
          <label className="block">{config.llm_provider === "vertex" ? "Gemini model" : "Model name"}
            <input required list={config.llm_provider === "vertex" ? "vertex-models" : undefined} value={config.llm_model} onChange={event => setConfig({ ...config, llm_model: event.target.value })} placeholder={config.llm_provider === "vertex" ? "gemini-3.5-flash" : "e.g. openrouter/free or your local model ID"} className={fieldClass} />
          </label>
          <datalist id="vertex-models"><option value="gemini-3.5-flash" /><option value="gemini-3.8-flash" /></datalist>
          <label className="block">{config.llm_provider === "vertex" ? "Google Cloud API key" : "API key"}
            <input required={config.llm_provider === "vertex" && !retainsKey} type="password" autoComplete="new-password" value={key} onChange={event => setKey(event.target.value)} placeholder={retainsKey ? "Saved key retained when left blank" : config.llm_provider === "vertex" ? "Paste Google Cloud API key" : "API key (leave blank for keyless tunnel/local server)"} className={fieldClass} />
          </label>
          <div className="block">
            <div className="flex items-center justify-between">
              <label htmlFor="model-temperature-slider">Temperature</label>
              <span className="text-xs font-medium text-troy-peach tabular-nums">
                {Number(config.llm_temperature).toFixed(1)}
              </span>
            </div>
            <input
              id="model-temperature-slider"
              type="range"
              min="0"
              max="2"
              step="0.1"
              value={config.llm_temperature}
              onChange={event => setConfig({ ...config, llm_temperature: Number(event.target.value) })}
              className="mt-2 w-full cursor-pointer accent-troy-peach"
            />
            <div className="mt-1 flex justify-between text-[11px] text-troy-muted">
              <span>0.0 · Precise</span>
              <span>1.0 · Balanced</span>
              <span>2.0 · Creative</span>
            </div>
          </div>
          {!isPersonalByok && <>
            <label className="flex items-center gap-2"><input type="checkbox" checked={config.enable_classifier} onChange={event => setConfig({ ...config, enable_classifier: event.target.checked })} />Use a separate category classifier</label>
            {config.enable_classifier && <>
              <label className="block">{config.llm_provider === "vertex" ? "Gemini classifier model" : "Classifier model"}<input required value={config.classifier_model} onChange={event => setConfig({ ...config, classifier_model: event.target.value })} className={fieldClass} /></label>
              {config.llm_provider === "openai" && <label className="block">Classifier API URL<input type="url" placeholder="Leave blank to use the main API URL" value={config.classifier_base_url} onChange={event => setConfig({ ...config, classifier_base_url: event.target.value })} className={fieldClass} /></label>}
            </>}
          </>}
          <div className="flex flex-wrap gap-3 pt-2">
            <button type="button" onClick={() => action(false)} className="rounded-lg border border-troy-muted/25 px-4 py-2.5 disabled:opacity-50">Test connection</button>
            <button type="submit" className="rounded-lg bg-troy-peach px-4 py-2.5 font-medium text-troy-navy disabled:opacity-50">{busy ? "Working…" : isPersonalByok ? "Save for my session" : "Save configuration"}</button>
            {usingByok && (
              <button
                type="button"
                onClick={() => {
                  clearByokConfig();
                  setUsingByok(false);
                  setKey("");
                  setMessage("Cleared personal BYOK settings. Using server default.");
                }}
                className="rounded-lg border border-rose-400/30 px-3 py-2.5 text-xs text-rose-200 hover:bg-rose-500/15"
              >
                Use server default
              </button>
            )}
          </div>
        </fieldset>
      </form>}
      {message && <p role="status" className="mt-4 text-sm text-troy-muted">{message}</p>}
    </dialog>
  </>;
}
