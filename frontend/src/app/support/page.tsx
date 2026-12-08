"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import {
  ArrowUp,
  CaretDown,
  CaretRight,
  CheckCircle,
  LockKey,
  ShieldWarning,
  Ticket,
  Wrench,
  XCircle,
} from "@phosphor-icons/react";
import {
  ChatMessage,
  ChatResponse,
  CrmUser,
  SupportTicket,
  fetchThread,
  fetchCrmUsers,
  fetchTickets,
  sendSupportReply,
  streamApproval,
} from "@/lib/api";
import { ThinkingIndicator } from "@/components/ThinkingIndicator";
import { TopBar } from "@/components/TopBar";
import { MessageActions } from "@/components/MessageActions";
import { MarkdownMessage } from "@/components/MarkdownMessage";
import { SilkWaveBackground } from "@/components/SilkWaveBackground";

const CATEGORY_LABELS: Record<string, string> = {
  account_auth: "Account & sign-in", billing_payments: "Billing & payments",
  orders_delivery: "Orders & delivery", subscription_management: "Subscriptions",
  technical_support: "Technical support", product_enquiries: "Product enquiries",
  returns_warranty: "Returns & warranty", customer_complaints: "Complaints",
  security_privacy: "Security & privacy", feature_feedback: "Feedback",
  general_support: "General support",
};
function readable(value: string) {
  return CATEGORY_LABELS[value] || value.replaceAll("_", " ").replace(/^./, c => c.toUpperCase());
}
function ticketStatus(value: string) {
  return value === "awaiting_approval" ? "Approval required" : value === "troy_thinking" ? "Troy working" : readable(value);
}

function AnimatedDots({ label }: { label: string }) {
  const shouldReduceMotion = useReducedMotion();
  return (
    <span className="inline-flex items-center gap-1" aria-label={label}>
      {[0, 1, 2].map((dot) => (
        <motion.span
          key={dot}
          className="h-1.5 w-1.5 rounded-full bg-troy-peach"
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
    <div className="">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="inline-flex items-center gap-1.5 text-[11px] font-mono text-zinc-500 hover:text-troy-muted transition py-0.5"
      >
        {open ? <CaretDown size={11} /> : <CaretRight size={11} />}
        <Wrench size={11} className="text-troy-muted" />
        <span className="text-troy-muted">{message.name}</span>
        <span className="text-zinc-600">completed</span>
      </button>
      {open && (
        <pre className="mt-1.5 text-[11px] font-mono bg-black/50 border border-white/[0.08] rounded-lg p-3 text-troy-muted overflow-x-auto max-h-40">
          {message.content}
        </pre>
      )}
    </div>
  );
}

export default function SupportDeskPage() {
  const [customer, setCustomer] = useState<CrmUser | null>(null);
  const [customerLoading, setCustomerLoading] = useState(false);
  const [tickets, setTickets] = useState<SupportTicket[]>([]);
  const [pendingCount, setPendingCount] = useState<number>(0);
  const [filter, setFilter] = useState<"all" | "awaiting_approval" | "active" | "resolved">("active");
  const [preferredThreadId, setSelectedThreadId] = useState<string | null>(null);
  const [loadedThread, setThreadData] = useState<ChatResponse | null>(null);
  const [approvalNote, setApprovalNote] = useState<string>("");
  const [replyInput, setReplyInput] = useState<string>("");
  const [streamingStatus, setStreamingStatus] = useState("Thinking");
  const [streamingText, setStreamingText] = useState<string>("");
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const loadTickets = useCallback(async () => {
    try {
      const res = await fetchTickets();
      setTickets(res.tickets);
      setPendingCount(res.pending_approvals);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load tickets.");
    }
  }, []);

  const filteredTickets = useMemo(() => {
    if (filter === "all") return tickets;
    return tickets.filter((t) => filter === "active" ? t.status !== "resolved" : t.status === filter);
  }, [tickets, filter]);

  useEffect(() => {
    loadTickets();
    const timer = setInterval(loadTickets, 1500);
    return () => clearInterval(timer);
  }, [loadTickets]);

  const selectedTicket = useMemo(
    () => filteredTickets.find(ticket => ticket.thread_id === preferredThreadId) || filteredTickets[0] || null,
    [filteredTickets, preferredThreadId]
  );
  const selectedThreadId = selectedTicket?.thread_id ?? null;
  const threadData = loadedThread?.thread_id === selectedThreadId ? loadedThread : null;

  useEffect(() => {
    if (!selectedThreadId) return;
    let cancelled = false;
    let inFlight = false;
    async function refreshThread() {
      if (inFlight) return;
      inFlight = true;
      try {
        const data = await fetchThread(selectedThreadId!);
        if (!cancelled) setThreadData(data);
      } catch {
        // Keep the last successful response during transient polling failures.
      } finally { inFlight = false; }
    }
    refreshThread();
    const intervalMs = selectedTicket?.status === "troy_thinking" ? 700 : 1500;
    const timer = setInterval(refreshThread, intervalMs);
    return () => { cancelled = true; clearInterval(timer); };
  }, [selectedThreadId, selectedTicket?.status]);

  useEffect(() => {
    let cancelled = false;
    setCustomer(null);
    setCustomerLoading(Boolean(selectedTicket?.user_email));
    if (!selectedTicket?.user_email) return;
    fetchCrmUsers().then(({ users }) => {
      if (!cancelled) setCustomer(users.find(user => user.email.toLowerCase() === selectedTicket.user_email.toLowerCase()) || null);
    }).catch(() => {
      // Ticket details remain available if the CRM lookup fails.
    }).finally(() => { if (!cancelled) setCustomerLoading(false); });
    return () => { cancelled = true; };
  }, [selectedTicket?.user_email, selectedTicket?.status]);

  async function handleApproval(approved: boolean) {
    if (!selectedThreadId || submitting) return;
    setError(null);
    setSubmitting(true);
    setStreamingText("");
    try {
      setStreamingStatus("Thinking");
      await streamApproval(selectedThreadId, approved, approvalNote, {
        onStatus: setStreamingStatus,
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

  return (
    <div className="relative h-[100dvh] bg-troy-navy text-troy-text flex flex-col overflow-hidden">
      <SilkWaveBackground />

      <TopBar />

      {/* Main Split View */}
      <main className="relative z-10 flex-1 min-h-0 max-w-6xl w-full mx-auto p-4 sm:p-6 grid grid-cols-1 md:grid-cols-12 gap-4 overflow-hidden">
        {/* Left: Active Tickets Queue */}
        <section className="md:col-span-4 min-h-0 h-full rounded-3xl border border-white/[0.12] bg-troy-navy/80 backdrop-blur-2xl shadow-[inset_0_1px_0_rgba(255,255,255,0.10),0_24px_80px_rgba(0,0,0,0.75)] flex flex-col overflow-hidden">
          <div className="p-4 border-b border-white/[0.08] space-y-3">
            <div className="flex items-center justify-between">
              <h1 className="text-sm font-semibold text-troy-text flex items-center gap-2">
                <Ticket size={15} className="text-troy-muted" />
                Active Tickets
              </h1>
              <span className="text-xs text-troy-muted tabular-nums whitespace-nowrap">Total: {filteredTickets.length}</span>
            </div>

            {error && <p role="alert" className="text-xs text-rose-200">{error}</p>}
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
                  className={`px-2.5 py-1 rounded-full text-xs font-medium border transition ${
                    filter === tab.id
                      ? "bg-troy-peach text-troy-navy border-troy-peach"
                      : "bg-troy-navy/90 text-troy-muted border-troy-muted/20 hover:bg-troy-peach/10 hover:border-troy-peach/30"
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex-1 overflow-y-auto p-2.5 space-y-2">
            {filteredTickets.length === 0 && (
              <div className="text-center py-10 px-4 text-sm leading-relaxed text-troy-muted">
                {filter === "active" ? "No active tickets. New customer requests will appear here." : "No tickets in this view."}
              </div>
            )}

            {filteredTickets.map((t, index) => {
              const isSelected = t.thread_id === selectedThreadId;
              return (
                <div
                  key={t.thread_id}
                  className={`flex items-center w-full rounded-2xl border transition ${
                    isSelected
                      ? "bg-troy-peach/10 border-troy-peach/40"
                      : "bg-troy-navy/70 border-troy-muted/15 hover:bg-troy-peach/5 hover:border-troy-peach/25"
                  }`}
                >
                  <button type="button" onClick={() => setSelectedThreadId(t.thread_id)} aria-pressed={isSelected} className="flex-1 min-w-0 text-left p-3 rounded-2xl focus-visible:outline-2 focus-visible:outline-troy-peach">
                  <div className="flex items-center justify-between gap-2 mb-2">
                    <span className="text-xs font-medium text-troy-peach tabular-nums">Ticket {String(index + 1).padStart(2, "0")}</span>
                    <span className="text-xs text-troy-muted">{ticketStatus(t.status)}</span>
                  </div>
                  <div className="mb-1">
                    <span className="text-sm font-semibold text-troy-text truncate">
                      {t.customer_name || t.user_email || "Anonymous User"}
                    </span>

                  </div>

                  <p className="text-xs text-troy-muted truncate mb-2">{t.user_email || "Email unavailable"}</p>
                  <div className="flex flex-wrap items-center gap-1.5 text-xs text-troy-muted mb-1.5">
                    <span>Category: {readable(t.category)}</span>
                    {t.pending_tool && (
                      <>
                        <span>·</span>
                        <span className="text-troy-text">Action: {readable(t.pending_tool)}</span>
                      </>
                    )}
                    {t.is_typing && (
                      <>
                        <span>·</span>
                        <span className="text-troy-text">typing...</span>
                      </>
                    )}
                  </div>

                  <p className="text-sm text-troy-muted line-clamp-2 leading-relaxed">
                    <span className="font-medium text-troy-text">Latest: </span>{t.last_message || (t.is_typing ? "Customer is typing..." : "No messages yet")}
                  </p>
                  </button>

                </div>
              );
            })}
          </div>
        </section>

        {/* Right: Ticket Transcript & Approval Console */}
        <section className="md:col-span-8 min-h-0 h-full rounded-3xl border border-white/[0.12] bg-troy-navy/80 backdrop-blur-2xl shadow-[inset_0_1px_0_rgba(255,255,255,0.10),0_24px_80px_rgba(0,0,0,0.75)] flex flex-col overflow-hidden">
          {!selectedTicket ? (
            <div className="flex-1 flex flex-col items-center justify-center text-center p-8 text-zinc-500 space-y-2">
              <Ticket size={28} className="text-zinc-600" />
              <p className="text-sm text-troy-muted">{filter === "awaiting_approval" ? "No tickets awaiting approval" : filter === "resolved" ? "No resolved tickets" : filter === "active" ? "No active tickets" : "No tickets to display"}</p>
              <p className="text-xs max-w-sm">
                Review Troy&apos;s diagnostic tool calls and approve or reject high-risk actions from here.
              </p>
            </div>
          ) : (
            <>
              <div className="px-5 py-3.5 border-b border-white/[0.08] flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-xs text-troy-peach mb-1 tabular-nums">Ticket {String(filteredTickets.findIndex(ticket => ticket.thread_id === selectedThreadId) + 1).padStart(2, "0")}</p>
                  <h2 className="text-base font-semibold text-troy-text break-words">
                    {selectedTicket.customer_name || selectedTicket.user_email || "Guest customer"}
                  </h2>
                </div>
                <span className={`text-xs px-2.5 py-1 rounded-full border ${selectedTicket.status === "resolved" ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-200" : "border-troy-peach/25 bg-troy-peach/10 text-troy-peach"}`}>
                  {ticketStatus(selectedTicket.status)}
                </span>
              </div>

              <div className="flex-1 overflow-y-auto p-5 space-y-5">
                <section aria-label="User details" className="rounded-2xl border border-troy-muted/15 bg-troy-navy/60 p-4 space-y-3">
                  <h3 className="text-sm font-semibold text-troy-peach">User details</h3>
                  <dl className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-3 text-sm">
                    {[
                      ["Name", customer?.name || selectedTicket.customer_name || "Not provided"],
                      ["Email", selectedTicket.user_email || "Not provided"],
                      ["Customer ID", customer?.id],
                      ["Account status", customer?.status ? readable(customer.status) : undefined],
                      ["Phone", customer ? customer.phone || "Not provided" : undefined],
                      ["Account role", customer?.role ? readable(customer.role) : undefined],
                    ].map(([label, value]) => (
                      <div key={label} className="min-w-0">
                        <dt className="text-xs text-troy-muted mb-0.5">{label}</dt>
                        <dd className="text-troy-text break-words">{value || (customerLoading ? "Loading?" : "Unavailable")}</dd>
                      </div>
                    ))}
                  </dl>
                </section>

                <section aria-label="Issue" className="rounded-2xl border border-troy-muted/15 p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold text-troy-peach">Issue</h3>
                    <span className="text-xs text-troy-muted">Category: {readable(selectedTicket.category)}</span>
                  </div>
                  <div className="text-sm">
                    <p className="text-xs text-troy-muted mb-1">{threadData?.thread_id === selectedThreadId && threadData.messages.some(message => message.role === "human") ? "Original request" : "Latest message"}</p>
                    <p className="text-troy-text whitespace-pre-wrap break-words">{threadData?.thread_id === selectedThreadId
                      ? threadData.messages.find(message => message.role === "human")?.content || selectedTicket.last_message || "No request recorded"
                      : selectedTicket.last_message || "Loading request?"}</p>
                  </div>
                  {selectedTicket.pending_tool && <p className="text-xs text-troy-muted">Pending action: <span className="text-troy-text">{readable(selectedTicket.pending_tool)}</span></p>}
                  <details className="text-xs text-troy-muted border-t border-troy-muted/10 pt-3">
                    <summary className="cursor-pointer hover:text-troy-peach">Conversation details</summary>
                    <dl className="mt-2 space-y-1">
                      <dt>Conversation ID</dt>
                      <dd className="font-mono break-all text-troy-text select-all">{selectedTicket.thread_id}</dd>
                    </dl>
                  </details>
                </section>

                <h3 className="text-sm font-semibold text-troy-peach border-b border-troy-muted/15 pb-2">Conversation</h3>
                {(!threadData || threadData.messages.length === 0) && selectedTicket.last_message && (
                  <div className="flex justify-end">
                    <div className="max-w-[78%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed bg-white/[0.08] border border-white/[0.1] text-troy-text">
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
                        <div className="max-w-[78%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed bg-white/[0.08] border border-white/[0.1] text-troy-text">
                          <p className="text-xs text-troy-muted mb-1">Customer</p>
                          <p className="whitespace-pre-wrap">{m.content}</p>
                        </div>
                      </div>
                    );
                  }
                  return (
                    <div key={idx} className="flex items-start gap-3">
                      <div className="flex-1 min-w-0 space-y-2">
                        {m.content && <><p className="text-xs text-troy-muted">{m.content.startsWith("**[") ? "Support specialist" : "Troy"}</p><MarkdownMessage content={m.content} /><MessageActions key={`${selectedThreadId}-${idx}`} content={m.content} threadId={selectedThreadId!} messageIndex={idx} streaming={submitting} /></>}
                        {m.tool_calls && m.tool_calls.length > 0 && (
                          <div className="flex flex-wrap gap-1.5">
                            {m.tool_calls.map((tc) => (
                              <span
                                key={tc.id}
                                className="inline-flex items-center gap-1 text-[11px] font-mono px-2 py-0.5 rounded-md bg-white/[0.05] text-troy-muted border border-white/[0.08]"
                              >
                                <Wrench size={10} className="text-troy-muted" />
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
                    <div className="inline-flex items-center gap-2 rounded-2xl px-3.5 py-2 text-xs text-troy-muted bg-white/[0.06] border border-white/[0.1]">
                      <span>Customer is typing</span>
                      <AnimatedDots label="Customer is typing" />
                    </div>
                  </div>
                )}

                {/* Live Troy Thinking Dots + Animated Bars / Streaming Text */}
                {(selectedTicket.status === "troy_thinking" || submitting || streamingText || threadData?.streaming_reply) && (
                  <div className="flex items-start gap-3">
                    <div className="flex-1 min-w-0">
                      {streamingText || threadData?.streaming_reply ? (
                        <MarkdownMessage content={streamingText || threadData?.streaming_reply || ""} />
                      ) : (
                        <div className="space-y-2.5 pt-2">
                          <ThinkingIndicator label={streamingStatus} />
                        </div>
                      )}
                    </div>
                  </div>
                )}

                {/* Troy Navy Glass Human Approval Card */}
                {!submitting && threadData?.interrupt_payload && (
                  <div className="rounded-2xl border border-troy-peach/25 bg-troy-navy/80 backdrop-blur-2xl shadow-[inset_0_1px_0_rgba(255,255,255,0.16),0_16px_40px_rgba(0,0,0,0.45)] p-4 space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 text-troy-text">
                        <LockKey size={15} weight="fill" className="text-troy-peach" />
                        <span className="text-xs font-semibold">Human Approval Required</span>
                      </div>
                      <span className="text-[11px] font-mono px-2 py-0.5 rounded-md bg-troy-peach/10 border border-troy-peach/30 text-troy-peach">
                        {threadData.interrupt_payload.tool_name}
                      </span>
                    </div>
                    <p className="text-xs text-troy-text leading-relaxed">
                      {threadData.interrupt_payload.risk_reason}
                    </p>
                    <pre className="text-[11px] font-mono bg-troy-navy p-2.5 rounded-lg border border-white/[0.1] overflow-x-auto text-troy-text">
                      {JSON.stringify(threadData.interrupt_payload.args, null, 2)}
                    </pre>
                    <input
                      type="text"
                      value={approvalNote}
                      onChange={(e) => setApprovalNote(e.target.value)}
                      placeholder="Optional operator note (e.g. Verified ticket #104)"
                      className="w-full bg-troy-navy/90 border border-white/[0.14] rounded-lg px-3 py-1.5 text-xs text-troy-text placeholder:text-troy-muted focus:outline-none focus:border-troy-peach/50"
                    />
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => handleApproval(true)}
                        disabled={submitting}
                        className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-troy-peach text-troy-navy hover:bg-[#ffd5be] disabled:opacity-50 active:scale-[0.98] transition"
                      >
                        <CheckCircle size={14} weight="bold" />
                        Approve
                      </button>
                      <button
                        type="button"
                        onClick={() => handleApproval(false)}
                        disabled={submitting}
                        className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold rounded-lg border border-rose-400/30 bg-rose-500/10 hover:bg-rose-500/20 text-rose-200 disabled:opacity-50 active:scale-[0.98] transition"
                      >
                        <XCircle size={14} weight="bold" />
                        Reject
                      </button>
                    </div>
                  </div>
                )}

                {threadData?.conversation_closed && !submitting && (
                  <div className="inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs text-emerald-200">
                    <CheckCircle size={14} weight="fill" />
                    <span>Issue resolved — conversation ended</span>
                  </div>
                )}

                {error && (
                  <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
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
                className="p-3.5 border-t border-white/[0.08] bg-troy-navy/90 flex items-center gap-2"
              >
                <label htmlFor="support-reply" className="sr-only">Reply as support specialist</label>
                <input
                  id="support-reply"
                  type="text"
                  value={replyInput}
                  onChange={(e) => setReplyInput(e.target.value)}
                  disabled={submitting}
                  placeholder="Reply directly as Support Agent..."
                  className="flex-1 bg-troy-navy/90 border border-troy-muted/20 rounded-xl px-3.5 py-2 text-xs text-troy-text placeholder:text-troy-muted focus:outline-none focus:border-troy-peach/50"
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
