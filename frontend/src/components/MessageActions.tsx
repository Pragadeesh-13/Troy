"use client";

import { memo, useEffect, useId, useRef, useState } from "react";
import { Check, Copy, Flag, X } from "@phosphor-icons/react";
import { customerReplyText } from "@/lib/reply-format";
import { reportAgentMessage } from "@/lib/api";

export const MessageActions = memo(function MessageActions({ content, threadId, messageIndex, streaming = false }: {
  content: string; threadId: string; messageIndex: number; streaming?: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const [copied, setCopied] = useState(false);
  const [reported, setReported] = useState(false);
  const [reason, setReason] = useState("Incorrect or misleading answer");
  const [details, setDetails] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [copyError, setCopyError] = useState("");

  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), 1800);
    return () => clearTimeout(timer);
  }, [copied]);

  const iconButton = "inline-flex h-8 w-8 items-center justify-center rounded-full text-troy-muted hover:bg-troy-peach/10 hover:text-troy-peach focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-troy-peach disabled:opacity-40 transition-colors";

  if (streaming) return null;

  return <>
    <div className="mt-2 flex items-center gap-1" role="group" aria-label="Reply actions">
      <button type="button" title={copied ? "Copied" : "Copy reply"} aria-label={copied ? "Copied" : "Copy reply"} className={iconButton} onClick={async () => {
        setCopyError("");
        try { await navigator.clipboard.writeText(customerReplyText(content)); setCopied(true); }
        catch { setCopyError("Could not copy. Please select and copy the reply."); }
      }}>{copied ? <Check size={16} /> : <Copy size={16} />}</button>
      <button type="button" title={reported ? "Reply reported" : "Report reply"} aria-label={reported ? "Reply reported" : "Report reply"} disabled={streaming || reported} className={iconButton} onClick={() => {
        setError(""); dialog.current?.showModal();
      }}><Flag size={16} weight={reported ? "fill" : "regular"} /></button>
      <span className="sr-only" role="status">{copied ? "Reply copied" : reported ? "Report saved" : ""}</span>
    </div>
    {copyError && <p role="alert" className="text-xs text-rose-200">{copyError}</p>}
    <dialog ref={dialog} aria-labelledby={titleId} className="m-auto w-[min(440px,92vw)] max-h-[90dvh] overflow-y-auto rounded-2xl border border-troy-muted/20 bg-troy-navy p-5 text-troy-text shadow-2xl backdrop:bg-black/70">
      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 id={titleId} className="text-lg font-semibold">Report reply</h2>
        <button type="button" aria-label="Close report" className={iconButton} onClick={() => dialog.current?.close()}><X size={18} /></button>
      </div>
      <form className="space-y-4 text-sm" onSubmit={async event => {
        event.preventDefault();
        if (busy) return;
        setBusy(true); setError("");
        try {
          await reportAgentMessage(threadId, messageIndex, details.trim() ? `${reason}: ${details.trim()}` : reason, content);
          setReported(true); dialog.current?.close();
        } catch { setError("Could not save your report. Please try again."); }
        finally { setBusy(false); }
      }}>
        <label className="block space-y-1.5"><span>Reason</span>
          <select value={reason} onChange={event => setReason(event.target.value)} className="w-full rounded-lg border border-troy-muted/25 bg-troy-navy p-2.5 focus:outline-troy-peach">
            <option>Incorrect or misleading answer</option><option>Unhelpful response</option><option>Inappropriate content</option><option>Privacy concern</option><option>Other</option>
          </select>
        </label>
        <label className="block space-y-1.5"><span>Details (optional)</span>
          <textarea rows={3} maxLength={900} value={details} onChange={event => setDetails(event.target.value)} className="w-full resize-y rounded-lg border border-troy-muted/25 bg-troy-navy p-2.5 focus:outline-troy-peach" />
        </label>
        {error && <p role="alert" className="text-rose-200">{error}</p>}
        <button type="submit" disabled={busy} className="rounded-lg bg-troy-peach px-4 py-2 font-medium text-troy-navy hover:bg-[#ffd5be] disabled:opacity-50">{busy ? "Saving…" : "Submit report"}</button>
      </form>
    </dialog>
  </>;
});
