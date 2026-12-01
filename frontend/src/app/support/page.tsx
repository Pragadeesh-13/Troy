"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "motion/react";
import {
  ArrowClockwise,
  ArrowLeft,
  ArrowUp,
  CaretDown,
  CaretRight,
  CheckCircle,
  LockKey,
  ShieldWarning,
  Ticket,
  Trash,
  Wrench,
  XCircle,
} from "@phosphor-icons/react";
import {
  ChatMessage,
  ChatResponse,
  SupportTicket,
  clearTickets,
  fetchThread,
  fetchTickets,
  sendSupportReply,
  streamApproval,
} from "@/lib/api";
import { MarkdownMessage } from "@/components/MarkdownMessage";
import { SilkWaveBackground } from "@/components/SilkWaveBackground";

function AnimatedDots({ label }: { label: string }) {
  const shouldReduceMotion = useReducedMotion();
  return (
    <span className="inline-flex items-center gap-1" aria-label={label}>
      {[0, 1, 2].map((dot) => (
        <motion.span
          key={dot}
          className="h-1.5 w-1.5 rounded-full bg-zinc-300"
          animate={
            shouldReduceMotion
              ? { opacity: 0.7 }
              : { opacity: [0.25, 1, 0.25], y: [0, -3, 0] }
          }
          transition={{
            duration: 0.9,
            repeat: Infinity,
            delay: dot * 0.18,
            ease: "easeInOut",
          }}
        />
      ))}
    </span>
  );
}

function SupportToolRow({ message }: { message: ChatMessage }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="pl-9">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="inline-flex items-center gap-1.5 text-[11px] font-mono text-zinc-500 hover:text-zinc-300 transition py-0.5"
      >
        {open ? <CaretDown size={11} /> : <CaretRight size={11} />}
        <Wrench size={11} className="text-zinc-400" />
        <span className="text-zinc-300">{message.name}</span>
        <span className="text-zinc-600">completed</span>
      </button>
      {open && (
        <pre className="mt-1.5 text-[11px] font-mono bg-black/50 border border-white/[0.08] rounded-lg p-3 text-zinc-400 overflow-x-auto max-h-40">
          {message.content}
        </pre>
      )}
    </div>
  );
}

export default function SupportDeskPage() {
  const [tickets, setTickets] = useState<SupportTicket[]>([]);
  const [pendingCount, setPendingCount] = useState<number>(0);
  const [filter, setFilter] = useState<"all" | "awaiting_approval" | "active" | "resolved">("all");
  const [selectedThreadId, setSelectedThreadId] = useState<string | null>(null);
  const [threadData, setThreadData] = useState<ChatResponse | null>(null);
  const [approvalNote, setApprovalNote] = useState<string>("");
  const [replyInput, setReplyInput] = useState<string>("");
  const [streamingText, setStreamingText] = useState<string>("");
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const loadTickets = useCallback(async () => {
    try {
      const res = await fetchTickets();
      setTickets(res.tickets);
      setPendingCount(res.pending_approvals);
      setSelectedThreadId((prev) => {
        if (prev && res.tickets.some((t) => t.thread_id === prev)) return prev;
        return res.tickets[0]?.thread_id ?? null;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load tickets.");
    }
  }, []);

  const loadThread = useCallback(async (tid: string) => {
    try {
      const data = await fetchThread(tid);
      setThreadData(data);
    } catch {
      setThreadData(null);
    }
  }, []);

  const filteredTickets = useMemo(() => {
    if (filter === "all") return tickets;
    return tickets.filter((t) => t.status === filter);
  }, [tickets, filter]);

  useEffect(() => {
    loadTickets();
    const timer = setInterval(loadTickets, 1500);
    return () => clearInterval(timer);
  }, [loadTickets]);

  const selectedTicket = useMemo(
    () => tickets.find((t) => t.thread_id === selectedThreadId) || null,
    [tickets, selectedThreadId]
  );

  useEffect(() => {
    if (!selectedThreadId) {
      setThreadData(null);
      return;
    }
    loadThread(selectedThreadId);
    const intervalMs = selectedTicket?.status === "troy_thinking" ? 700 : 1500;
    const timer = setInterval(() => loadThread(selectedThreadId), intervalMs);
    return () => clearInterval(timer);
  }, [selectedThreadId, selectedTicket?.status, loadThread]);

  async function handleApproval(approved: boolean) {
    if (!selectedThreadId || submitting) return;
    setError(null);
    setSubmitting(true);
    setStreamingText("");
    try {
      await streamApproval(selectedThreadId, approved, approvalNote, {
        onToken: (token) => {
          setStreamingText((prev) => prev + token);
        },
        onDone: async (updated) => {
          setThreadData(updated);
          setApprovalNote("");
          setStreamingText("");
          await loadTickets();
        },
        onError: (detail) => setError(detail),
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit approval decision.");
    } finally {
      setStreamingText("");
      setSubmitting(false);
    }
  }

  async function handleSendReply() {
    const text = replyInput.trim();
    if (!selectedThreadId || !text || submitting) return;
    setError(null);
    setSubmitting(true);
    try {
      const updated = await sendSupportReply(selectedThreadId, text);
      setThreadData(updated);
      setReplyInput("");
      await loadTickets();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send support reply.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleClearTickets() {
    setError(null);
    try {
      await clearTickets();
      setTickets([]);
      setPendingCount(0);
      setSelectedThreadId(null);
      setThreadData(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to clear tickets.");
    }
  }

  return (
    <div className="relative h-[100dvh] bg-[#050506] text-zinc-100 flex flex-col overflow-hidden">
      <SilkWaveBackground />

      {/* Support Desk Header */}
      <header className="relative z-30 h-14 px-5 flex items-center justify-between border-b border-white/[0.08] bg-black/40 backdrop-blur-xl shrink-0">
        <div className="flex items-center gap-2">
          <span className="text-lg font-semibold tracking-tight text-white">Troy.</span>
        </div>

        <div className="flex items-center gap-2.5">
          {pendingCount > 0 && (
            <span className="inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full bg-rose-500/20 border border-rose-500/40 text-rose-200">
              <ShieldWarning size={14} weight="fill" />
              {pendingCount} Pending Approval{pendingCount > 1 ? "s" : ""}
            </span>
          )}
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 text-xs text-zinc-300 hover:text-white transition px-2.5 py-1 rounded-md border border-white/[0.08] bg-white/[0.03] hover:bg-white/[0.08]"
          >
            <ArrowLeft size={13} />
            Customer View
          </Link>
          <button
            type="button"
            onClick={handleClearTickets}
            className="inline-flex items-center gap-1.5 text-xs text-zinc-300 hover:text-white px-2.5 py-1 rounded-md border border-white/[0.08] bg-white/[0.03] hover:bg-white/[0.08] transition"
          >
            <Trash size={13} />
            Clear Tickets
          </button>
          <button
            type="button"
            onClick={() => {
              loadTickets();
              if (selectedThreadId) loadThread(selectedThreadId);
            }}
            className="inline-flex items-center gap-1.5 text-xs text-zinc-300 hover:text-white px-2.5 py-1 rounded-md border border-white/[0.08] bg-white/[0.03] hover:bg-white/[0.08] transition"
          >
            <ArrowClockwise size={13} />
            Refresh
          </button>
        </div>
      </header>

      {/* Main Split View */}
      <main className="relative z-10 flex-1 min-h-0 max-w-6xl w-full mx-auto p-4 sm:p-6 grid grid-cols-1 md:grid-cols-12 gap-4 overflow-hidden">
        {/* Left: Active Tickets Queue */}
        <section className="md:col-span-4 min-h-0 h-full rounded-3xl border border-white/[0.12] bg-black/55 backdrop-blur-2xl shadow-[inset_0_1px_0_rgba(255,255,255,0.10),0_24px_80px_rgba(0,0,0,0.75)] flex flex-col overflow-hidden">
          <div className="p-4 border-b border-white/[0.08] space-y-3">
            <div className="flex items-center justify-between">
              <h1 className="text-sm font-semibold text-zinc-100 flex items-center gap-2">
                <Ticket size={15} className="text-zinc-300" />
                Active Tickets
              </h1>
              <span className="text-[11px] font-mono text-zinc-400">{tickets.length} total</span>
            </div>

            <div className="flex flex-wrap gap-1.5">
              {(
                [
                  { id: "all", label: "All" },
                  { id: "awaiting_approval", label: `Approvals (${pendingCount})` },
                  { id: "active", label: "Active" },
                  { id: "resolved", label: "Resolved" },
                ] as const
              ).map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setFilter(tab.id)}
                  className={`px-2.5 py-1 rounded-full text-[11px] font-medium border transition ${
                    filter === tab.id
                      ? "bg-white text-zinc-950 border-white"
                      : "bg-white/[0.04] text-zinc-300 border-white/[0.08] hover:bg-white/[0.08]"
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex-1 overflow-y-auto p-2.5 space-y-2">
            {filteredTickets.length === 0 && (
              <div className="text-center py-10 px-4 text-xs text-zinc-500">
                No tickets in this view yet. Start a conversation in Customer View to see live tickets here.
              </div>
            )}

            {filteredTickets.map((t) => {
              const isSelected = t.thread_id === selectedThreadId;
              const isPending = t.status === "awaiting_approval";
              return (
                <button
                  key={t.thread_id}
                  type="button"
                  onClick={() => setSelectedThreadId(t.thread_id)}
                  className={`w-full text-left p-3 rounded-2xl border transition ${
                    isSelected
                      ? "bg-white/[0.12] border-white/[0.25]"
                      : "bg-white/[0.03] border-white/[0.07] hover:bg-white/[0.07]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="text-xs font-semibold text-zinc-100 truncate">
                      {t.customer_name || t.user_email || "Anonymous User"}
                    </span>
                    <span
                      className={`text-[10px] font-mono px-2 py-0.5 rounded-full border shrink-0 ${
                        isPending
                          ? "bg-rose-500/20 border-rose-500/40 text-rose-200"
                          : t.status === "resolved"
                          ? "bg-emerald-500/15 border-emerald-500/30 text-emerald-200"
                          : "bg-white/[0.08] border-white/[0.12] text-zinc-300"
                      }`}
                    >
                      {isPending
                        ? "Approval Required"
                        : t.status === "troy_thinking"
                        ? "Troy thinking"
                        : t.status}
                    </span>
                  </div>

                  <div className="flex items-center gap-1.5 text-[11px] font-mono text-zinc-400 mb-1.5">
                    <span>{t.category}</span>
                    {t.pending_tool && (
                      <>
                        <span>·</span>
                        <span className="text-zinc-200">{t.pending_tool}</span>
                      </>
                    )}
                    {t.is_typing && (
                      <>
                        <span>·</span>
                        <span className="text-zinc-200">typing...</span>
                      </>
                    )}
                  </div>

                  <p className="text-xs text-zinc-300 line-clamp-2 leading-relaxed">
                    {t.last_message || (t.is_typing ? "Customer is typing..." : "No messages yet")}
                  </p>
                </button>
              );
            })}
          </div>
        </section>

        {/* Right: Ticket Transcript & Approval Console */}
        <section className="md:col-span-8 min-h-0 h-full rounded-3xl border border-white/[0.12] bg-black/55 backdrop-blur-2xl shadow-[inset_0_1px_0_rgba(255,255,255,0.10),0_24px_80px_rgba(0,0,0,0.75)] flex flex-col overflow-hidden">
          {!selectedTicket ? (
            <div className="flex-1 flex flex-col items-center justify-center text-center p-8 text-zinc-500 space-y-2">
              <Ticket size={28} className="text-zinc-600" />
              <p className="text-sm text-zinc-300">Select an active ticket to inspect</p>
              <p className="text-xs max-w-sm">
                Review Troy&apos;s diagnostic tool calls and approve or reject high-risk actions from here.
              </p>
            </div>
          ) : (
            <>
              <div className="px-5 py-3.5 border-b border-white/[0.08] flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <div className="text-sm font-semibold text-zinc-100 truncate">
                    {selectedTicket.customer_name || selectedTicket.user_email || selectedTicket.thread_id}
                  </div>
                  <div className="text-[11px] font-mono text-zinc-400 truncate">
                    {selectedTicket.user_email} · {selectedTicket.thread_id}
                  </div>
                </div>
                <span className="text-[11px] font-mono px-2.5 py-1 rounded-full bg-white/[0.06] border border-white/[0.12] text-zinc-300 shrink-0">
                  {selectedTicket.category}
                </span>
              </div>

              <div className="flex-1 overflow-y-auto p-5 space-y-4">
                {(!threadData || threadData.messages.length === 0) && selectedTicket.last_message && (
                  <div className="flex justify-end">
                    <div className="max-w-[78%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed bg-white/[0.08] border border-white/[0.1] text-zinc-100">
                      <p className="whitespace-pre-wrap">{selectedTicket.last_message}</p>
                    </div>
                  </div>
                )}

                {(threadData?.messages || []).map((m, idx) => {
                  if (m.role === "tool") {
                    return <SupportToolRow key={idx} message={m} />;
                  }
                  if (m.role === "human") {
                    return (
                      <div key={idx} className="flex justify-end">
                        <div className="max-w-[78%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed bg-white/[0.08] border border-white/[0.1] text-zinc-100">
                          <p className="whitespace-pre-wrap">{m.content}</p>
                        </div>
                      </div>
                    );
                  }
                  return (
                    <div key={idx} className="flex items-start gap-3">
                      <div className="h-8 w-8 rounded-full overflow-hidden bg-black ring-1 ring-white/15 shrink-0 mt-0.5">
                        <img
                          src="/troy-pfp.gif"
                          alt="Troy"
                          className="h-full w-full object-cover scale-[1.85]"
                        />
                      </div>
                      <div className="flex-1 min-w-0 space-y-2">
                        {m.content && <MarkdownMessage content={m.content} />}
                        {m.tool_calls && m.tool_calls.length > 0 && (
                          <div className="flex flex-wrap gap-1.5">
                            {m.tool_calls.map((tc) => (
                              <span
                                key={tc.id}
                                className="inline-flex items-center gap-1 text-[11px] font-mono px-2 py-0.5 rounded-md bg-white/[0.05] text-zinc-300 border border-white/[0.08]"
                              >
                                <Wrench size={10} className="text-zinc-400" />
                                {tc.name}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}

                {/* Live Customer Typing Indicator */}
                {selectedTicket.is_typing && (
                  <div className="flex justify-end">
                    <div className="inline-flex items-center gap-2 rounded-2xl px-3.5 py-2 text-xs text-zinc-300 bg-white/[0.06] border border-white/[0.1]">
                      <span>Customer is typing</span>
                      <AnimatedDots label="Customer is typing" />
                    </div>
                  </div>
                )}

                {/* Live Troy Thinking Dots + Animated Bars / Streaming Text */}
                {(selectedTicket.status === "troy_thinking" || submitting || streamingText || threadData?.streaming_reply) && (
                  <div className="flex items-start gap-3">
                    <div className="h-8 w-8 rounded-full overflow-hidden bg-black ring-1 ring-white/15 shrink-0 mt-0.5">
                      <img
                        src="/troy-pfp.gif"
                        alt="Troy"
                        className="h-full w-full object-cover scale-[1.85]"
                      />
                    </div>
                    <div className="flex-1 min-w-0">
                      {streamingText || threadData?.streaming_reply ? (
                        <MarkdownMessage content={streamingText || threadData?.streaming_reply || ""} />
                      ) : (
                        <div className="space-y-2.5 pt-2">
                          <AnimatedDots label="Troy is thinking" />
                          <div className="w-56 space-y-2">
                            <div className="h-2.5 w-24 rounded bg-white/10 animate-pulse" />
                            <div className="h-2.5 w-full rounded bg-white/[0.06] animate-pulse" />
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                )}

                {/* Frosted White Glass Human Approval Card */}
                {!submitting && threadData?.interrupt_payload && (
                  <div className="ml-11 rounded-2xl border border-white/[0.18] bg-white/[0.08] backdrop-blur-2xl shadow-[inset_0_1px_0_rgba(255,255,255,0.16),0_16px_40px_rgba(0,0,0,0.45)] p-4 space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 text-zinc-100">
                        <LockKey size={15} weight="fill" className="text-zinc-200" />
                        <span className="text-xs font-semibold">Human Approval Required</span>
                      </div>
                      <span className="text-[11px] font-mono px-2 py-0.5 rounded-md bg-white/[0.10] border border-white/[0.16] text-zinc-100">
                        {threadData.interrupt_payload.tool_name}
                      </span>
                    </div>
                    <p className="text-xs text-zinc-200 leading-relaxed">
                      {threadData.interrupt_payload.risk_reason}
                    </p>
                    <pre className="text-[11px] font-mono bg-black/45 p-2.5 rounded-lg border border-white/[0.1] overflow-x-auto text-zinc-200">
                      {JSON.stringify(threadData.interrupt_payload.args, null, 2)}
                    </pre>
                    <input
                      type="text"
                      value={approvalNote}
                      onChange={(e) => setApprovalNote(e.target.value)}
                      placeholder="Optional operator note (e.g. Verified ticket #104)"
                      className="w-full bg-black/35 border border-white/[0.14] rounded-lg px-3 py-1.5 text-xs text-zinc-100 placeholder:text-zinc-400 focus:outline-none focus:border-white/35"
                    />
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => handleApproval(true)}
                        disabled={submitting}
                        className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-white text-zinc-950 hover:bg-zinc-200 disabled:opacity-50 active:scale-[0.98] transition"
                      >
                        <CheckCircle size={14} weight="bold" />
                        Approve
                      </button>
                      <button
                        type="button"
                        onClick={() => handleApproval(false)}
                        disabled={submitting}
                        className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-rose-600 hover:bg-rose-500 text-white disabled:opacity-50 active:scale-[0.98] transition"
                      >
                        <XCircle size={14} weight="bold" />
                        Reject
                      </button>
                    </div>
                  </div>
                )}

                {threadData?.conversation_closed && !submitting && (
                  <div className="ml-11 inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs text-emerald-200">
                    <CheckCircle size={14} weight="fill" />
                    <span>Issue resolved — conversation ended</span>
                  </div>
                )}

                {error && (
                  <div className="ml-11 rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
                    {error}
                  </div>
                )}
              </div>

              {/* Support Agent Direct Takeover Reply */}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  handleSendReply();
                }}
                className="p-3.5 border-t border-white/[0.08] bg-black/35 flex items-center gap-2"
              >
                <input
                  type="text"
                  value={replyInput}
                  onChange={(e) => setReplyInput(e.target.value)}
                  disabled={submitting}
                  placeholder="Reply directly as Support Agent..."
                  className="flex-1 bg-white/[0.04] border border-white/[0.12] rounded-xl px-3.5 py-2 text-xs text-zinc-100 placeholder:text-zinc-400 focus:outline-none focus:border-white/30"
                />
                <button
                  type="submit"
                  aria-label="Send support reply"
                  disabled={submitting || !replyInput.trim()}
                  className="h-8 w-8 rounded-full bg-white text-zinc-950 flex items-center justify-center hover:bg-zinc-200 disabled:opacity-40 active:scale-[0.96] transition shrink-0"
                >
                  <ArrowUp size={15} weight="bold" />
                </button>
              </form>
            </>
          )}
        </section>
      </main>
    </div>
  );
}
