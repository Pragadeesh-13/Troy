"use client";

import { useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import {
  CaretDown,
  CaretRight,
  CheckCircle,
  LockKey,
  PaperPlaneTilt,
  TerminalWindow,
  UserCircle,
  Wrench,
  XCircle,
} from "@phosphor-icons/react";
import { ChatMessage, CrmUser, InterruptPayload } from "@/lib/api";

export interface ScenarioPreset {
  id: number;
  tag: string;
  label: string;
  name: string;
  email: string;
  prompt: string;
}

interface ChatPanelProps {
  presets: ScenarioPreset[];
  selectedEmail: string;
  onSelectEmail: (email: string) => void;
  activeUser: CrmUser | null;
  messages: ChatMessage[];
  interrupt: InterruptPayload | null;
  approvalNote: string;
  onApprovalNoteChange: (note: string) => void;
  onApprove: (approved: boolean) => void;
  input: string;
  onInputChange: (val: string) => void;
  onSend: (customPrompt?: string, overrideEmail?: string) => void;
  loading: boolean;
  error: string | null;
}

function ToolResultRow({ message }: { message: ChatMessage }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="pl-9">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="inline-flex items-center gap-1.5 text-[11px] font-mono text-zinc-500 hover:text-zinc-300 transition py-0.5"
      >
        {open ? <CaretDown size={11} /> : <CaretRight size={11} />}
        <Wrench size={11} className="text-violet-400" />
        <span className="text-zinc-300 font-medium">{message.name}</span>
        <span className="text-zinc-600">completed</span>
      </button>
      {open && (
        <pre className="mt-1.5 text-[11px] font-mono bg-[#0c0c0f] border border-white/[0.07] rounded-md p-2.5 text-zinc-400 overflow-x-auto max-h-40">
          {message.content}
        </pre>
      )}
    </div>
  );
}

export function ChatPanel({
  presets,
  selectedEmail,
  onSelectEmail,
  activeUser,
  messages,
  interrupt,
  approvalNote,
  onApprovalNoteChange,
  onApprove,
  input,
  onInputChange,
  onSend,
  loading,
  error,
}: ChatPanelProps) {
  const shouldReduceMotion = useReducedMotion();
  const transitionSpring = shouldReduceMotion
    ? { duration: 0 }
    : { type: "spring" as const, stiffness: 300, damping: 28 };

  return (
    <section className="lg:col-span-7 flex flex-col lg:border-r border-white/[0.08] h-[calc(100dvh-56px)] bg-[#09090b]">
      {/* Context Bar */}
      <div className="px-5 py-2.5 border-b border-white/[0.07] bg-[#0c0c0f] flex flex-wrap items-center gap-2.5">
        <div className="flex items-center gap-1.5 text-xs font-medium text-zinc-500">
          <UserCircle size={15} />
          <span>Customer</span>
        </div>
        <select
          aria-label="Customer Persona"
          value={selectedEmail}
          onChange={(e) => onSelectEmail(e.target.value)}
          className="bg-[#141418] border border-white/[0.08] rounded-md px-2.5 py-1 text-xs text-zinc-100 flex-1 min-w-[210px] focus:outline-none focus:border-violet-500/60"
        >
          {presets.map((p) => (
            <option key={p.email} value={p.email}>
              {p.id}. {p.label} ({p.name})
            </option>
          ))}
        </select>
        {activeUser && (
          <span
            className={`text-[11px] font-mono px-2 py-0.5 rounded-md border ${
              activeUser.status === "active"
                ? "bg-emerald-500/10 border-emerald-500/25 text-emerald-300"
                : "bg-amber-500/10 border-amber-500/25 text-amber-300"
            }`}
          >
            {activeUser.status}
          </span>
        )}
        <button
          onClick={() => {
            const preset = presets.find((p) => p.email === selectedEmail);
            if (preset) onSend(preset.prompt);
          }}
          disabled={loading || !!interrupt}
          className="px-3 py-1 text-xs font-semibold rounded-md bg-violet-600 text-white hover:bg-violet-500 disabled:opacity-40 active:scale-[0.98] transition whitespace-nowrap"
        >
          Run Scenario
        </button>
      </div>

      {/* Message Stream */}
      <div className="flex-1 overflow-y-auto px-6 py-5 space-y-4">
        {messages.length === 0 && (
          <div className="py-6 space-y-6 max-w-2xl">
            <div className="space-y-1.5">
              <div className="inline-flex items-center gap-1.5 text-xs font-mono text-violet-400 font-medium">
                <TerminalWindow size={14} />
                <span>Category 01</span>
              </div>
              <h2 className="text-lg font-semibold tracking-tight text-zinc-100">
                Account &amp; Authentication
              </h2>
              <p className="text-xs text-zinc-400 leading-relaxed max-w-lg">
                Select any seeded customer scenario below to test Troy. Diagnostic tools run automatically; high-risk mutations pause at the approval gate.
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              {presets.map((p) => (
                <button
                  key={p.id}
                  onClick={() => {
                    onSelectEmail(p.email);
                    onSend(p.prompt, p.email);
                  }}
                  disabled={loading}
                  className="text-left p-3 rounded-lg border border-white/[0.07] bg-white/[0.02] hover:bg-white/[0.05] hover:border-violet-500/40 active:scale-[0.98] transition group"
                >
                  <div className="flex items-center justify-between text-[11px] font-mono text-zinc-500 mb-1.5">
                    <span>0{p.id}</span>
                    <span className="text-zinc-500 group-hover:text-violet-400 transition font-medium">
                      {p.tag}
                    </span>
                  </div>
                  <div className="text-xs font-semibold text-zinc-100">{p.label}</div>
                  <div className="text-[11px] text-zinc-500 truncate mt-0.5">{p.name}</div>
                </button>
              ))}
            </div>
          </div>
        )}

        <AnimatePresence initial={false}>
          {messages.map((m, idx) => {
            if (m.role === "tool") {
              return <ToolResultRow key={idx} message={m} />;
            }

            const isHuman = m.role === "human";
            if (isHuman) {
              return (
                <motion.div
                  key={idx}
                  initial={shouldReduceMotion ? false : { opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={transitionSpring}
                  className="flex justify-end"
                >
                  <div className="max-w-[78%] rounded-lg px-3.5 py-2.5 text-sm leading-relaxed bg-violet-600 text-white">
                    <p className="whitespace-pre-wrap">{m.content}</p>
                  </div>
                </motion.div>
              );
            }

            return (
              <motion.div
                key={idx}
                initial={shouldReduceMotion ? false : { opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={transitionSpring}
                className="flex items-start gap-3"
              >
                <div className="h-6 w-6 rounded-md bg-violet-500/15 border border-violet-500/30 text-violet-400 flex items-center justify-center font-mono text-[11px] font-bold shrink-0 mt-0.5">
                  T
                </div>
                <div className="flex-1 min-w-0 space-y-2">
                  {m.content && (
                    <p className="text-sm leading-relaxed text-zinc-200 whitespace-pre-wrap">
                      {m.content}
                    </p>
                  )}
                  {m.tool_calls && m.tool_calls.length > 0 && (
                    <div className="flex flex-wrap gap-1.5">
                      {m.tool_calls.map((tc) => (
                        <span
                          key={tc.id}
                          className="inline-flex items-center gap-1 text-[11px] font-mono px-2 py-0.5 rounded-md bg-[#131317] text-zinc-300 border border-white/[0.08]"
                        >
                          <Wrench size={10} className="text-violet-400" />
                          {tc.name}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </motion.div>
            );
          })}
        </AnimatePresence>

        {loading && (
          <div className="flex items-start gap-3">
            <div className="h-6 w-6 rounded-md bg-violet-500/15 border border-violet-500/30 text-violet-400 flex items-center justify-center font-mono text-[11px] font-bold shrink-0">
              T
            </div>
            <div className="w-56 space-y-2 pt-1">
              <div className="h-2.5 w-24 rounded bg-zinc-800 animate-pulse" />
              <div className="h-2.5 w-full rounded bg-zinc-800/70 animate-pulse" />
            </div>
          </div>
        )}

        {/* Inline HITL Approval Card */}
        <AnimatePresence>
          {interrupt && (
            <motion.div
              initial={shouldReduceMotion ? false : { opacity: 0, scale: 0.99, y: 6 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.99 }}
              transition={transitionSpring}
              className="ml-9 rounded-lg border border-amber-500/40 bg-amber-500/[0.06] p-4 space-y-3"
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-amber-300">
                  <LockKey size={15} weight="fill" />
                  <span className="text-xs font-semibold tracking-tight">
                    Human Approval Required
                  </span>
                </div>
                <span className="text-[11px] font-mono px-2 py-0.5 rounded-md bg-amber-500/15 border border-amber-500/30 text-amber-200">
                  {interrupt.tool_name}
                </span>
              </div>
              <p className="text-xs text-zinc-300 leading-relaxed">{interrupt.risk_reason}</p>
              <pre className="text-[11px] font-mono bg-[#09090b] p-2.5 rounded-md border border-white/[0.07] overflow-x-auto text-zinc-300">
                {JSON.stringify(interrupt.args, null, 2)}
              </pre>
              <div>
                <label htmlFor="operator-note" className="block text-[11px] font-medium text-zinc-400 mb-1">
                  Operator Note (optional)
                </label>
                <input
                  id="operator-note"
                  type="text"
                  value={approvalNote}
                  onChange={(e) => onApprovalNoteChange(e.target.value)}
                  placeholder="Verified identity via ticket #104"
                  className="w-full bg-[#09090b] border border-white/[0.09] rounded-md px-3 py-1.5 text-xs text-zinc-100 placeholder:text-zinc-600 focus:outline-none focus:border-violet-500/60"
                />
              </div>
              <div className="flex items-center gap-2 pt-0.5">
                <button
                  onClick={() => onApprove(true)}
                  disabled={loading}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold rounded-md bg-violet-600 hover:bg-violet-500 text-white disabled:opacity-50 active:scale-[0.98] transition whitespace-nowrap"
                >
                  <CheckCircle size={14} weight="bold" />
                  Approve
                </button>
                <button
                  onClick={() => onApprove(false)}
                  disabled={loading}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold rounded-md bg-rose-600 hover:bg-rose-500 text-white disabled:opacity-50 active:scale-[0.98] transition whitespace-nowrap"
                >
                  <XCircle size={14} weight="bold" />
                  Reject
                </button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {error && (
          <div className="ml-9 rounded-md border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
            {error}
          </div>
        )}
      </div>

      {/* Composer */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          onSend();
        }}
        className="p-3.5 border-t border-white/[0.07] bg-[#0c0c0f] flex gap-2"
      >
        <input
          type="text"
          value={input}
          onChange={(e) => onInputChange(e.target.value)}
          disabled={loading || !!interrupt}
          placeholder={interrupt ? "Resolve pending approval above..." : "Message Troy..."}
          className="flex-1 bg-[#141418] border border-white/[0.08] rounded-md px-3 py-2 text-sm text-zinc-100 placeholder:text-zinc-500 disabled:opacity-50 focus:outline-none focus:border-violet-500/60"
        />
        <button
          type="submit"
          disabled={loading || !!interrupt || !input.trim()}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold rounded-md bg-violet-600 hover:bg-violet-500 text-white disabled:opacity-40 active:scale-[0.98] transition whitespace-nowrap"
        >
          <PaperPlaneTilt size={14} weight="bold" />
          Send
        </button>
      </form>
    </section>
  );
}
