"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import {
  ArrowUp,
  CaretDown,
  CaretRight,
  Check,
  CheckCircle,
  LockKey,
  Pause,
  Play,
  Ticket,
  Trash,
  Funnel,
  XCircle,
} from "@phosphor-icons/react";
import {
  ChatMessage,
  ChatResponse,
  CrmUser,
  SupportTicket,
  closeTicket,
  deleteTicket,
  fetchCrmUsers,
  fetchTickets,
  invalidateApiCache,
  sendSupportReply,
  setTroyPaused,
  streamApproval,
} from "@/lib/api";
import { useThreadObserver } from "@/lib/useThreadObserver";
import { statusIcon, ThinkingIndicator } from "@/components/ThinkingIndicator";
import { ReadableData } from "@/components/ReadableData";
import { LoadingProgress } from "@/components/LoadingProgress";
import { toolActivityLabel, toolCompletedLabel } from "@/lib/tool-format";
import { completedActivityLabel } from "@/lib/activity-history";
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

function formatTicketTimestamp(value?: string | null) {
  if (!value) return "Unavailable";
  const normalized = value.includes("T") ? value : `${value.replace(" ", "T")}Z`;
  const date = new Date(normalized);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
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
  const activityLabel = toolActivityLabel(message.name);
  const Icon = statusIcon(activityLabel);
  return (
    <div>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="inline-flex items-center gap-2 py-1 text-sm text-zinc-300 hover:text-troy-text transition"
      >
        <Icon size={16} className="shrink-0 text-zinc-300" aria-hidden="true" />
        <span>{toolCompletedLabel(message.name)}</span>
        {open ? <CaretDown size={13} className="text-zinc-500" /> : <CaretRight size={13} className="text-zinc-500" />}
      </button>
      {open && (
        <div className="mt-1 ml-6 pl-0.5 py-1">
          <ReadableData data={message.content} />
        </div>
      )}
    </div>
  );
}

const TRANSIENT_STATUSES = new Set([
  "classifying request",
  "investigating issue",
  "investigating",
  "thinking",
  "resuming action",
  "preparing the next step",
  "preparing suggested replies",
]);

function isLiveToolStatus(label?: string): boolean {
  if (!label) return false;
  const normalized = label.trim().replace(/\.+$/, "").toLowerCase();
  return Boolean(normalized) && !TRANSIENT_STATUSES.has(normalized);
}

function trailingCommittedToolLabels(messages: ChatMessage[]): Set<string> {
  const labels = new Set<string>();
  for (let i = messages.length - 1; i >= 0; i -= 1) {
    const m = messages[i];
    if (m.role === "tool") {
      labels.add(toolCompletedLabel(m.name));
    } else if (m.role === "human" || (m.role === "ai" && m.content)) {
      break;
    }
  }
  return labels;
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
  const [liveStepsState, setLiveStepsState] = useState<{ threadId: string; activeStatus: string; completed: string[] }>({
    threadId: "",
    activeStatus: "",
    completed: [],
  });
  const [closing, setClosing] = useState(false);
  const [togglingTroy, setTogglingTroy] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [detailTab, setDetailTab] = useState<"details" | "conversation">("conversation");
  const [selectedCategories, setSelectedCategories] = useState<string[]>([]);
  const [seenCounts, setSeenCounts] = useState<Record<string, number>>(() => {
    if (typeof window === "undefined") return {};
    try {
      const saved = JSON.parse(sessionStorage.getItem("troy_support_seen_counts") || "{}");
      return saved && typeof saved === "object" ? saved : {};
    } catch {
      return {};
    }
  });
  const [categoryFilterOpen, setCategoryFilterOpen] = useState(false);
  const filterMenuRef = useRef<HTMLDivElement | null>(null);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [ticketsLoaded, setTicketsLoaded] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const ticketsInFlightRef = useRef(false);
  const ticketsRequestIdRef = useRef(0);
  const loadTickets = useCallback(async (options?: { skipIfBusy?: boolean; fresh?: boolean }) => {
    if (options?.skipIfBusy && ticketsInFlightRef.current) return;
    ticketsInFlightRef.current = true;
    const requestId = ++ticketsRequestIdRef.current;
    try {
      const res = await fetchTickets(options?.fresh ? { fresh: true } : undefined);
      if (requestId !== ticketsRequestIdRef.current) return;
      setTickets(res.tickets);
      setPendingCount(res.pending_approvals);
    } catch (err) {
      if (requestId === ticketsRequestIdRef.current) {
        setError(err instanceof Error ? err.message : "Failed to load tickets.");
      }
    } finally {
      if (requestId === ticketsRequestIdRef.current) {
        ticketsInFlightRef.current = false;
        setTicketsLoaded(true);
      }
    }
  }, []);

  useEffect(() => {
    if (!categoryFilterOpen) return;
    function handleOutside(event: MouseEvent) {
      if (filterMenuRef.current && !filterMenuRef.current.contains(event.target as Node)) {
        setCategoryFilterOpen(false);
      }
    }
    function handleKey(event: KeyboardEvent) {
      if (event.key === "Escape") setCategoryFilterOpen(false);
    }
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("keydown", handleKey);
    };
  }, [categoryFilterOpen]);

  const statusFilteredTickets = useMemo(() => {
    return tickets.filter(ticket => {
      if (filter === "all") return true;
      if (filter === "active") return !["resolved", "closed"].includes(ticket.status);
      if (filter === "resolved") return ["resolved", "closed"].includes(ticket.status);
      return ticket.status === filter;
    });
  }, [tickets, filter]);

  const categoryCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const ticket of statusFilteredTickets) {
      counts[ticket.category] = (counts[ticket.category] || 0) + 1;
    }
    return counts;
  }, [statusFilteredTickets]);

  const filteredTickets = useMemo(() => {
    if (selectedCategories.length === 0) return statusFilteredTickets;
    return statusFilteredTickets.filter(ticket => selectedCategories.includes(ticket.category));
  }, [statusFilteredTickets, selectedCategories]);

  function toggleCategory(value: string) {
    setSelectedCategories(prev =>
      prev.includes(value) ? prev.filter(item => item !== value) : [...prev, value]
    );
  }

  useEffect(() => {
    void loadTickets();
    const timer = setInterval(() => {
      if (typeof document !== "undefined" && document.hidden) return;
      void loadTickets({ skipIfBusy: true });
    }, 2500);
    const handleVisibility = () => {
      if (typeof document !== "undefined" && !document.hidden) void loadTickets({ skipIfBusy: true });
    };
    document.addEventListener("visibilitychange", handleVisibility);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", handleVisibility);
    };
  }, [loadTickets]);

  const selectedTicket = useMemo(
    () => filteredTickets.find(ticket => ticket.thread_id === preferredThreadId) || filteredTickets[0] || null,
    [filteredTickets, preferredThreadId]
  );
  const selectedThreadId = selectedTicket?.thread_id ?? null;
  const threadData = loadedThread?.thread_id === selectedThreadId ? loadedThread : null;

  useEffect(() => {
    if (!selectedTicket) return;
    const count = selectedTicket.message_count || 0;
    if (count <= (seenCounts[selectedTicket.thread_id] || 0)) return;
    setSeenCounts(prev => {
      const next = { ...prev, [selectedTicket.thread_id]: count };
      try {
        sessionStorage.setItem("troy_support_seen_counts", JSON.stringify(next));
      } catch {
        // Keep in memory if sessionStorage is unavailable.
      }
      return next;
    });
  }, [selectedTicket, seenCounts]);

  useThreadObserver(selectedThreadId, {
    enabled: Boolean(selectedThreadId),
    fallbackIntervalMs: 5000,
    onSnapshot: (data) => {
      setThreadData(data);
      setLiveStepsState((prev) => {
        if (!data.streaming_active) {
          return prev.threadId === data.thread_id && (prev.completed.length || prev.activeStatus)
            ? { threadId: data.thread_id, activeStatus: "", completed: [] }
            : prev;
        }
        const committed = trailingCommittedToolLabels(data.messages || []);
        const currentCompleted = prev.threadId === data.thread_id ? prev.completed : [];
        const remaining = currentCompleted.filter((step) => !committed.has(completedActivityLabel(step)));
        return {
          threadId: data.thread_id,
          activeStatus: prev.threadId === data.thread_id ? prev.activeStatus : (data.streaming_status || ""),
          completed: remaining,
        };
      });
    },
    onStatus: (label) => {
      const clean = label.trim().replace(/\.+$/, "");
      if (selectedThreadId && clean) {
        setLiveStepsState((prev) => {
          const sameThread = prev.threadId === selectedThreadId;
          const prevActive = sameThread ? prev.activeStatus : "";
          const prevCompleted = sameThread ? prev.completed : [];
          if (prevActive === clean) return prev;
          const nextCompleted =
            isLiveToolStatus(prevActive) && !prevCompleted.includes(prevActive)
              ? [...prevCompleted, prevActive]
              : prevCompleted;
          return { threadId: selectedThreadId, activeStatus: clean, completed: nextCompleted };
        });
      }
      setThreadData(previous => previous?.thread_id === selectedThreadId ? { ...previous, streaming_status: label, streaming_active: true } : previous);
    },
    onToken: (token, messageId) => {
      setThreadData(previous => {
        if (!previous || previous.thread_id !== selectedThreadId || previous.messages.some(message => message.id && message.id === messageId)) return previous;
        const text = previous.streaming_message_id === messageId ? (previous.streaming_reply || "") + token : token;
        return { ...previous, streaming_reply: text, streaming_message_id: messageId, streaming_active: true };
      });
    },
    onError: (detail) => setError(detail),
  });

  useEffect(() => {
    let cancelled = false;
    setCustomer(null);
    if (detailTab !== "details" || !selectedTicket?.user_email) {
      setCustomerLoading(false);
      return;
    }
    setCustomerLoading(true);
    fetchCrmUsers().then(({ users }) => {
      if (!cancelled) setCustomer(users.find(user => user.email.toLowerCase() === selectedTicket.user_email.toLowerCase()) || null);
    }).catch(() => {
      // Ticket details remain available if the CRM lookup fails.
    }).finally(() => { if (!cancelled) setCustomerLoading(false); });
    return () => { cancelled = true; };
  }, [selectedTicket?.user_email, selectedTicket?.status, detailTab]);

  async function handleApproval(approved: boolean) {
    if (!selectedThreadId || submitting) return;
    setError(null);
    setSubmitting(true);
    try {
      setStreamingStatus("Thinking");
      await streamApproval(selectedThreadId, approved, approvalNote, {
        onStatus: (label) => {
          setStreamingStatus(label);
          setThreadData(previous => previous?.thread_id === selectedThreadId ? { ...previous, streaming_status: label, streaming_active: true } : previous);
        },
        onDone: async (updated) => {
          setThreadData(updated);
          setApprovalNote("");
          invalidateApiCache("/api/crm");
          await loadTickets({ fresh: true });
        },
        onError: (detail) => setError(detail),
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit approval decision.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleCloseTicket() {
    if (!selectedThreadId || closing || submitting) return;
    setClosing(true); setError(null);
    try {
      await closeTicket(selectedThreadId);
      await loadTickets({ fresh: true });
    } catch (error) { setError(error instanceof Error ? error.message : "Could not close ticket."); }
    finally { setClosing(false); }
  }

  async function handleDeleteTicket(threadId: string) {
    if (deletingId || submitting) return;
    setDeletingId(threadId);
    setError(null);
    try {
      await deleteTicket(threadId);
      if (preferredThreadId === threadId) setSelectedThreadId(null);
      if (loadedThread?.thread_id === threadId) setThreadData(null);
      await loadTickets({ fresh: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete ticket.");
    } finally {
      setDeletingId(null);
    }
  }

  async function handleToggleTroy(paused: boolean) {
    if (!selectedThreadId || togglingTroy || submitting) return;
    setTogglingTroy(true);
    setError(null);
    try {
      await setTroyPaused(selectedThreadId, paused);
      setThreadData(prev => (prev && prev.thread_id === selectedThreadId ? { ...prev, troy_paused: paused } : prev));
      await loadTickets({ fresh: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update Troy status.");
    } finally {
      setTogglingTroy(false);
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
      await loadTickets({ fresh: true });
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
      <main className="relative z-10 flex-1 min-h-0 max-w-7xl w-full mx-auto p-4 sm:p-6 grid grid-cols-1 md:grid-cols-[410px_minmax(0,1fr)] gap-4 overflow-hidden">
        {/* Left: Active Tickets Queue */}
        <section className="min-h-0 h-full rounded-3xl border border-white/[0.12] bg-troy-navy/80 backdrop-blur-2xl shadow-[inset_0_1px_0_rgba(255,255,255,0.10),0_24px_80px_rgba(0,0,0,0.75)] flex flex-col overflow-hidden">
          <div className="p-4 border-b border-white/[0.08] space-y-3">
            <div className="flex items-center justify-between">
              <h1 className="text-sm font-semibold text-troy-text flex items-center gap-2">
                <Ticket size={15} className="text-troy-muted" />
                <span>Tickets</span>
                <span className="rounded-full bg-white/[0.08] px-2 py-0.5 text-[11px] font-medium text-troy-muted tabular-nums">
                  {filteredTickets.length}
                </span>
              </h1>
              <div className="relative flex items-center" ref={filterMenuRef}>
                <button
                  type="button"
                  title="Filter by category"
                  aria-label="Filter by category"
                  aria-expanded={categoryFilterOpen}
                  aria-haspopup="menu"
                  onClick={() => setCategoryFilterOpen(open => !open)}
                  className={`relative flex h-8 w-8 items-center justify-center rounded-full hover:bg-troy-peach/10 focus-visible:outline-2 focus-visible:outline-troy-peach ${categoryFilterOpen || selectedCategories.length > 0 ? "text-troy-peach bg-troy-peach/10" : "text-troy-muted"}`}
                >
                  <Funnel size={17} weight={selectedCategories.length > 0 ? "fill" : "regular"} />
                  {selectedCategories.length > 0 && (
                    <span className="absolute -top-0.5 -right-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-troy-peach px-1 text-[10px] font-semibold text-troy-navy tabular-nums">
                      {selectedCategories.length}
                    </span>
                  )}
                </button>

                {categoryFilterOpen && (
                  <div
                    role="menu"
                    aria-label="Filter by issue category"
                    className="absolute right-0 top-full mt-2 z-50 w-64 rounded-2xl border border-white/[0.14] bg-[#0e1b2e]/95 backdrop-blur-2xl shadow-[0_20px_50px_rgba(0,0,0,0.75)] py-1.5"
                  >
                    <div className="max-h-72 overflow-y-auto py-0.5">
                      {Object.entries(CATEGORY_LABELS).map(([value, label]) => {
                        const checked = selectedCategories.includes(value);
                        const count = categoryCounts[value] || 0;
                        return (
                          <label
                            key={value}
                            className={`group flex items-center justify-between gap-3 px-3.5 py-2 text-xs transition cursor-pointer ${
                              checked ? "bg-troy-peach/10 text-troy-text" : "text-troy-text/90 hover:bg-white/[0.06]"
                            }`}
                          >
                            <span className="flex items-center gap-2.5 min-w-0">
                              <input
                                type="checkbox"
                                checked={checked}
                                disabled={submitting}
                                onChange={() => toggleCategory(value)}
                                className="sr-only"
                              />
                              <span
                                aria-hidden="true"
                                className={`flex h-4 w-4 shrink-0 items-center justify-center rounded-full border transition ${
                                  checked
                                    ? "border-troy-peach bg-troy-peach text-troy-navy shadow-[0_0_8px_rgba(255,196,163,0.28)]"
                                    : "border-white/25 bg-white/[0.04] group-hover:border-troy-peach/60"
                                }`}
                              >
                                {checked && <Check size={11} weight="bold" />}
                              </span>
                              <span className="truncate">{label}</span>
                            </span>
                            <span className="text-[11px] text-troy-muted tabular-nums shrink-0">{count}</span>
                          </label>
                        );
                      })}
                    </div>
                    <div className="mt-1 border-t border-white/[0.08] px-3.5 pt-2 pb-1 flex items-center justify-between text-xs">
                      <button
                        type="button"
                        disabled={selectedCategories.length === 0 || submitting}
                        onClick={() => setSelectedCategories([])}
                        className="text-troy-muted hover:text-troy-peach disabled:opacity-35 transition"
                      >
                        Clear filters
                      </button>
                      <button
                        type="button"
                        onClick={() => setCategoryFilterOpen(false)}
                        className="font-medium text-troy-peach hover:underline"
                      >
                        Done
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </div>
            {error && <p role="alert" className="text-xs text-rose-200">{error}</p>}
            <div className="flex flex-nowrap items-center gap-1.5 overflow-x-auto">
              {(
                [
                  { id: "all", label: "All" },
                  { id: "awaiting_approval", label: `Approvals (${pendingCount})` },
                  { id: "active", label: "Active" },
                  { id: "resolved", label: "Closed / resolved" },
                ] as const
              ).map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  disabled={submitting} onClick={() => setFilter(tab.id)}
                  className={`whitespace-nowrap shrink-0 px-2.5 py-1 rounded-full text-xs font-medium border transition ${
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
            {!ticketsLoaded && (
              <LoadingProgress label="Loading tickets…" compact className="py-8" />
            )}

            {ticketsLoaded && filteredTickets.length === 0 && (
              <div className="text-center py-10 px-4 text-sm leading-relaxed text-troy-muted">
                {filter === "active" ? "No active tickets. New customer requests will appear here." : "No tickets in this view."}
              </div>
            )}

            {filteredTickets.map((t, index) => {
              const isSelected = t.thread_id === selectedThreadId;
              const isResolved = ["resolved", "closed"].includes(t.status);
              const isApproval = t.status === "awaiting_approval";
              const unreadCount = isSelected ? 0 : Math.max(0, (t.message_count || 0) - (seenCounts[t.thread_id] || 0));
              const cardClasses = isResolved
                ? isSelected
                  ? "bg-[#4DFF91] border-white/80 shadow-[0_6px_24px_rgba(57,255,136,0.35)]"
                  : "bg-[#39FF88] border-transparent hover:bg-[#52FF96]"
                : isApproval
                  ? isSelected
                    ? "bg-[#FFEB70] border-white/80 shadow-[0_6px_24px_rgba(255,228,77,0.35)]"
                    : "bg-[#FFE44D] border-transparent hover:bg-[#FFEA6B]"
                  : isSelected
                    ? "bg-[#FFB085] border-white/80 shadow-[0_6px_24px_rgba(255,159,110,0.35)]"
                    : "bg-[#FF9F6E] border-transparent hover:bg-[#FFA97D]";
              const titleColor = isResolved ? "text-[#062012]" : isApproval ? "text-[#1F1A00]" : "text-[#241005]";
              const mutedColor = isResolved ? "text-[#103D24]" : isApproval ? "text-[#473D06]" : "text-[#4A2310]";
              const labelColor = isResolved ? "text-[#062012]" : isApproval ? "text-[#1F1A00]" : "text-[#241005]";
              const badgeColor = isResolved
                ? "bg-[#062012] text-[#4DFF91]"
                : isApproval
                  ? "bg-[#1F1A00] text-[#FFE44D]"
                  : "bg-[#241005] text-[#FFB085]";
              const rightPad = isResolved && unreadCount > 0 ? "pr-16" : isResolved || unreadCount > 0 ? "pr-8" : "";
              return (
                <div
                  key={t.thread_id}
                  className={`relative w-full rounded-2xl border transition ${cardClasses}`}
                >
                  <button type="button" disabled={submitting} onClick={() => setSelectedThreadId(t.thread_id)} aria-pressed={isSelected} className="w-full min-w-0 text-left px-3.5 py-2.5 rounded-2xl focus-visible:outline-2 focus-visible:outline-troy-peach">
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <span className={`inline-flex items-center gap-1.5 text-xs font-bold tabular-nums ${labelColor}`}>
                        {isResolved && <CheckCircle size={13} weight="fill" aria-hidden="true" />}
                        {isApproval && <LockKey size={13} weight="fill" aria-hidden="true" />}
                        <span>Ticket {String(index + 1).padStart(2, "0")}</span>
                      </span>
                      <span className={`text-[11px] font-bold truncate ${mutedColor}`}>{readable(t.category)}</span>
                    </div>
                    <div className={`text-sm font-bold truncate mb-0.5 ${titleColor}`}>
                      {t.customer_name || t.user_email || "Anonymous User"}
                    </div>
                    {(t.pending_tool || t.is_typing) && (
                      <div className={`flex flex-wrap items-center gap-1.5 text-[11px] font-bold mb-0.5 ${labelColor}`}>
                        {t.pending_tool && <span>Action: {readable(t.pending_tool)}</span>}
                        {t.pending_tool && t.is_typing && <span>·</span>}
                        {t.is_typing && <span>typing...</span>}
                      </div>
                    )}
                    <p className={`text-xs truncate leading-relaxed ${mutedColor} ${rightPad}`}>
                      {t.last_message || (t.is_typing ? "Customer is typing..." : "No messages yet")}
                    </p>
                  </button>
                  {(unreadCount > 0 || isResolved) && (
                    <div className="absolute bottom-2 right-2.5 flex items-center gap-1.5">
                      {unreadCount > 0 && (
                        <span
                          aria-label={`${unreadCount} unread messages`}
                          title={`${unreadCount} unread message${unreadCount === 1 ? "" : "s"}`}
                          className={`flex h-5 min-w-5 items-center justify-center rounded-full px-1.5 text-[11px] font-bold tabular-nums ${badgeColor}`}
                        >
                          {unreadCount}
                        </span>
                      )}
                      {isResolved && (
                        <button
                          type="button"
                          disabled={deletingId === t.thread_id || submitting}
                          onClick={() => handleDeleteTicket(t.thread_id)}
                          title="Delete closed ticket"
                          aria-label={`Delete ticket ${String(index + 1).padStart(2, "0")}`}
                          className="flex h-7 w-7 items-center justify-center rounded-full text-[#2E464B] hover:bg-black/10 hover:text-[#0F171A] disabled:opacity-40 transition"
                        >
                          <Trash size={14} />
                        </button>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </section>

        {/* Right: Ticket Transcript & Approval Console */}
        <section className="min-h-0 h-full rounded-3xl border border-white/[0.12] bg-troy-navy/80 backdrop-blur-2xl shadow-[inset_0_1px_0_rgba(255,255,255,0.10),0_24px_80px_rgba(0,0,0,0.75)] flex flex-col overflow-hidden">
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
              <div className="px-5 py-3.5 border-b border-white/[0.08] space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-xs text-troy-peach mb-1 tabular-nums">Ticket {String(filteredTickets.findIndex(ticket => ticket.thread_id === selectedThreadId) + 1).padStart(2, "0")}</p>
                    <h2 className="text-base font-semibold text-troy-text break-words">
                      {selectedTicket.customer_name || selectedTicket.user_email || "Guest customer"}
                    </h2>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {!["closed", "resolved"].includes(selectedTicket.status) ? (
                      <>
                        {(() => {
                          const troyPaused = Boolean(threadData?.troy_paused ?? selectedTicket.troy_paused);
                          return (
                            <button
                              type="button"
                              disabled={togglingTroy || submitting || closing}
                              onClick={() => handleToggleTroy(!troyPaused)}
                              title={troyPaused ? "Let Troy resume replying to this customer" : "Pause Troy so you can speak directly with the customer"}
                              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium border transition disabled:opacity-40 ${
                                troyPaused
                                  ? "border-[#4DFF91]/40 bg-[#4DFF91]/15 text-[#4DFF91] hover:bg-[#4DFF91]/25"
                                  : "border-amber-400/35 bg-amber-400/10 text-amber-200 hover:bg-amber-400/20"
                              }`}
                            >
                              {troyPaused ? <Play size={14} weight="fill" /> : <Pause size={14} weight="fill" />}
                              {togglingTroy ? "Updating..." : troyPaused ? "Resume Troy" : "Pause Troy"}
                            </button>
                          );
                        })()}
                        <button type="button" disabled={closing || submitting || selectedTicket.status === "troy_thinking" || !!threadData?.streaming_active || !!threadData?.interrupt_payload || selectedTicket.status === "awaiting_approval"}
                          title={selectedTicket.status === "awaiting_approval" ? "Approve or reject the pending action before closing" : "Close this support ticket"}
                          onClick={handleCloseTicket} className="inline-flex items-center gap-1.5 rounded-lg bg-troy-peach px-3 py-1.5 text-xs font-medium text-troy-navy hover:bg-[#ffd5be] disabled:opacity-40">
                          <CheckCircle size={15} />{closing ? "Closing..." : "Mark as closed"}
                        </button>
                      </>
                    ) : (
                      <button type="button" disabled={deletingId === selectedTicket.thread_id || submitting}
                        title="Delete this closed ticket"
                        onClick={() => handleDeleteTicket(selectedTicket.thread_id)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-rose-400/30 bg-rose-500/10 px-3 py-1.5 text-xs font-medium text-rose-200 hover:bg-rose-500/20 disabled:opacity-40 transition">
                        <Trash size={15} />{deletingId === selectedTicket.thread_id ? "Deleting..." : "Delete ticket"}
                      </button>
                    )}
                  </div>
                </div>
                <div role="tablist" aria-label="Ticket sections" className="flex flex-nowrap items-center gap-1.5">
                  {(
                    [
                      { id: "details", label: "Details" },
                      { id: "conversation", label: "Conversation" },
                    ] as const
                  ).map((tab) => (
                    <button
                      key={tab.id}
                      type="button"
                      role="tab"
                      aria-selected={detailTab === tab.id}
                      onClick={() => setDetailTab(tab.id)}
                      className={`whitespace-nowrap px-3 py-1 rounded-full text-xs font-medium border transition ${
                        detailTab === tab.id
                          ? "bg-troy-peach text-troy-navy border-troy-peach"
                          : "bg-troy-navy/90 text-troy-muted border-troy-muted/20 hover:bg-troy-peach/10 hover:border-troy-peach/30"
                      }`}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex-1 overflow-y-auto p-5 space-y-5">
                {detailTab === "details" && (
                <section aria-label="Ticket details" className="rounded-2xl border border-troy-muted/15 bg-troy-navy/60 p-5 space-y-4">
                  <h3 className="text-sm font-semibold text-troy-peach">Ticket details</h3>
                  {customerLoading && !customer ? (
                    <LoadingProgress label="Loading customer details…" compact />
                  ) : (
                  <dl className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-4 text-sm">
                    {[
                      ["Name", customer?.name || selectedTicket.customer_name || "Not provided"],
                      ["Email", selectedTicket.user_email || "Not provided"],
                      ["Customer ID", customer?.id],
                      ["Account status", customer?.status ? readable(customer.status) : undefined],
                      ["Phone", customer ? customer.phone || "Not provided" : undefined],
                      ["CRM access role", customer?.role ? readable(customer.role) : undefined],
                      ["Issue category", readable(selectedTicket.category)],
                      ["Ticket raised", formatTicketTimestamp(selectedTicket.created_at || selectedTicket.updated_at)],
                      ["Conversation ID", selectedTicket.thread_id],
                    ].map(([label, value]) => (
                      <div key={label} className="min-w-0">
                        <dt title={label === "CRM access role" ? "Customer permission level in the CRM, such as Editor or Viewer." : undefined} className="text-xs text-troy-muted mb-0.5">{label}</dt>
                        <dd className={`text-troy-text break-words ${label === "Conversation ID" ? "font-mono text-xs select-all break-all" : ""}`}>{value || "Unavailable"}</dd>
                      </div>
                    ))}
                  </dl>
                  )}
                  {selectedTicket.pending_tool && (
                    <p className="text-xs text-troy-muted pt-1">
                      Pending action: <span className="text-troy-text">{readable(selectedTicket.pending_tool)}</span>
                    </p>
                  )}
                </section>
                )}

                {detailTab === "conversation" && (
                <>
                {!threadData ? (
                  <div className="flex flex-1 min-h-[260px] items-center justify-center">
                    <LoadingProgress label="Loading conversation…" />
                  </div>
                ) : threadData.messages.length === 0 && selectedTicket.last_message && (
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
                  if (!m.content) {
                    return null;
                  }
                  return (
                    <div key={idx} className="flex items-start gap-3">
                      <div className="flex-1 min-w-0 space-y-2">
                        <p className="text-xs text-troy-muted">{m.content.startsWith("**[") ? "Support specialist" : "Troy"}</p>
                        <MarkdownMessage content={m.content} />
                        <MessageActions key={`${selectedThreadId}-${idx}`} content={m.content} threadId={selectedThreadId!} messageIndex={idx} streaming={submitting} />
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

                {/* Pending live tool steps not yet committed to checkpoint */}
                {threadData?.streaming_active &&
                  liveStepsState.threadId === selectedThreadId &&
                  liveStepsState.completed.length > 0 && (() => {
                    const committed = trailingCommittedToolLabels(threadData.messages || []);
                    const pending = liveStepsState.completed.filter((step) => !committed.has(completedActivityLabel(step)));
                    return pending.map((step) => {
                      const Icon = statusIcon(step);
                      return (
                        <div key={step} className="inline-flex items-center gap-2 py-1 text-sm text-zinc-300">
                          <Icon size={16} className="shrink-0 text-zinc-300" aria-hidden="true" />
                          <span>{completedActivityLabel(step)}</span>
                        </div>
                      );
                    });
                  })()}

                {/* Live Troy Thinking Dots + Animated Bars / Streaming Text */}
                {(threadData?.streaming_active || submitting || threadData?.streaming_reply) && (
                  <div className="flex items-start gap-3">
                    <div className="flex-1 min-w-0">
                      {threadData?.streaming_reply ? (
                        <MarkdownMessage content={threadData.streaming_reply} />
                      ) : (
                        <div className="space-y-2.5 pt-2">
                          <ThinkingIndicator label={threadData?.streaming_status || streamingStatus} />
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
                      <span className="text-xs px-2.5 py-0.5 rounded-md bg-troy-peach/10 border border-troy-peach/30 text-troy-peach">
                        {toolActivityLabel(threadData.interrupt_payload.tool_name)}
                      </span>
                    </div>
                    <p className="text-xs text-troy-text leading-relaxed">
                      {threadData.interrupt_payload.risk_reason}
                    </p>
                    <div className="bg-troy-navy p-3 rounded-lg border border-white/[0.1] overflow-x-auto">
                      <ReadableData data={threadData.interrupt_payload.args} />
                    </div>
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
                  <div className="rounded-2xl bg-[#39FF88] px-4 py-2.5 flex items-center gap-2 text-xs font-bold text-[#062012] shadow-[0_6px_24px_rgba(57,255,136,0.28)]">
                    <CheckCircle size={15} weight="fill" className="shrink-0" />
                    <span>{threadData.ticket_status === "closed" ? "Ticket closed" : "Issue resolved"} — conversation ended.</span>
                  </div>
                )}

                {error && (
                  <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
                    {error}
                  </div>
                )}
                </>
                )}
              </div>

              {/* Support Agent Direct Takeover Reply */}
              {detailTab === "conversation" && (
              <div className="p-4 pt-2 space-y-2">
                {Boolean(threadData?.troy_paused ?? selectedTicket.troy_paused) && !threadData?.conversation_closed && (
                  <div className="flex items-center justify-between gap-2 rounded-xl border border-amber-400/25 bg-amber-400/10 px-3 py-1.5 text-xs text-amber-100">
                    <span>Troy is paused — you&apos;re speaking directly with the customer.</span>
                    <button
                      type="button"
                      disabled={togglingTroy || submitting}
                      onClick={() => handleToggleTroy(false)}
                      className="font-semibold text-[#4DFF91] hover:underline shrink-0"
                    >
                      Resume Troy
                    </button>
                  </div>
                )}
                <div className="relative rounded-2xl border border-white/[0.1] shadow-[0_16px_50px_rgba(0,0,0,0.65)] overflow-hidden">
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      handleSendReply();
                    }}
                    className="relative rounded-[15px] bg-troy-navy/90 backdrop-blur-xl p-2.5 flex items-center gap-2"
                  >
                    <label htmlFor="support-reply" className="sr-only">Reply as support specialist</label>
                    <input
                      id="support-reply"
                      type="text"
                      value={replyInput}
                      onChange={(e) => setReplyInput(e.target.value)}
                      disabled={submitting || !!threadData?.conversation_closed}
                      placeholder={threadData?.conversation_closed ? "Conversation ended." : "Reply directly as Support Agent..."}
                      className="flex-1 bg-transparent px-2.5 py-1.5 text-sm text-troy-text placeholder:text-troy-muted disabled:opacity-50 focus:outline-none"
                    />
                    <button
                      type="submit"
                      aria-label="Send support reply"
                      disabled={submitting || !!threadData?.conversation_closed || !replyInput.trim()}
                      className="h-8 w-8 rounded-full bg-troy-peach text-troy-navy flex items-center justify-center hover:bg-[#ffd5be] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-troy-peach disabled:opacity-50 active:scale-[0.96] transition shrink-0"
                    >
                      <ArrowUp size={16} weight="bold" />
                    </button>
                  </form>
                </div>
              </div>
              )}
            </>
          )}
        </section>
      </main>
    </div>
  );
}
