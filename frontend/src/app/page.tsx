"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import {
  ArrowUp,
  CaretDown,
  CaretRight,
  CheckCircle,
  Key,
  LockKey,
  ShieldCheck,
  ShieldWarning,
  UserCheck,
  Wrench,
  XCircle,
} from "@phosphor-icons/react";
import {
  AuditItem,
  ChatMessage,
  CrmDomainRecords,
  CrmUser,
  InterruptPayload,
  MemoryItem,
  fetchAuditLogs,
  fetchCrmRecords,
  fetchCrmUsers,
  fetchHealth,
  fetchThread,
  fetchTickets,
  fetchUserMemory,
  resetAndSeed,
  sendTypingStatus,
  streamApproval,
  streamChat,
} from "@/lib/api";
import { InspectorDrawer } from "@/components/InspectorDrawer";
import { MarkdownMessage } from "@/components/MarkdownMessage";
import { SilkWaveBackground } from "@/components/SilkWaveBackground";
import { TopBar } from "@/components/TopBar";

const SCENARIO_PRESETS = [
  { id: 1, tag: "Login", label: "Unable to log in", name: "Alex Mercer", email: "alex.login@example.com", prompt: "I cannot log into my account, it says locked." },
  { id: 2, tag: "Password", label: "Forgot password", name: "Beth Harmon", email: "beth.forgot@example.com", prompt: "I forgot my password, please send a reset link." },
  { id: 3, tag: "OTP", label: "OTP not received", name: "Carlos Mendez", email: "carlos.otp@example.com", prompt: "I am not receiving my SMS OTP code." },
  { id: 4, tag: "Suspension", label: "Account suspended", name: "Dana Scully", email: "dana.suspended@example.com", prompt: "My account is suspended, please unlock it." },
  { id: 5, tag: "Email", label: "Change email", name: "Evan Wright", email: "evan.email@example.com", prompt: "Please change my email to evan.new@example.com." },
  { id: 6, tag: "2FA", label: "2FA failure", name: "Fiona Gallagher", email: "fiona.2fa@example.com", prompt: "My authenticator 2FA codes keep failing." },
  { id: 7, tag: "Security", label: "Unauthorized access", name: "George Orwell", email: "george.hacked@example.com", prompt: "Someone unknown logged into my account. Lock it down." },
  { id: 8, tag: "Deletion", label: "Account deletion", name: "Hannah Abbott", email: "hannah.delete@example.com", prompt: "Please delete my CRM account." },
  { id: 9, tag: "RBAC", label: "Incorrect permissions", name: "Ian Malcolm", email: "ian.perms@example.com", prompt: "I only have viewer access and need editor permissions." },
  { id: 10, tag: "Billing", label: "Duplicate payment & billing", name: "Claire Underwood", email: "claire.billing@example.com", prompt: "I was charged twice for my Pro Plan and have an unrecognized $299 charge." },
  { id: 11, tag: "Orders", label: "Order & delivery issue", name: "Marcus Vance", email: "marcus.orders@example.com", prompt: "My order ord_302 says delivered but I never received it, and ord_301 is delayed." },
  { id: 12, tag: "Subscription", label: "Subscription & license", name: "Elena Rostova", email: "elena.sub@example.com", prompt: "My Enterprise subscription is active but features are unavailable and license activation failed." },
  { id: 13, tag: "Tech Support", label: "App crash & API errors", name: "Devon Brooks", email: "devon.tech@example.com", prompt: "The web app crashes on CSV upload and /api/v2/sync is returning 502 errors." },
  { id: 14, tag: "Product", label: "Product enquiry & specs", name: "Nina Patel", email: "nina.product@example.com", prompt: "Can you compare Troy SmartHub Pro and Troy Edge Gateway, including bulk pricing?" },
  { id: 15, tag: "Returns", label: "Warranty & return pickup", name: "Omar Farooq", email: "omar.returns@example.com", prompt: "What is the status of my warranty repair ret_701 and can we schedule return pickup?" },
  { id: 16, tag: "Complaints", label: "Escalate & compensation", name: "Rachel Zane", email: "rachel.complaint@example.com", prompt: "I waited 48 minutes across 3 unresolved tickets. I want to speak with a manager and request compensation." },
  { id: 17, tag: "Security", label: "Suspicious login & phishing", name: "Victor Stone", email: "victor.security@example.com", prompt: "I noticed a suspicious login from Frankfurt and received a phishing email." },
  { id: 18, tag: "Feedback", label: "Feature & UX feedback", name: "Sophia Chen", email: "sophia.feedback@example.com", prompt: "I'd like to request a Slack two-way sync feature and report keyboard accessibility feedback." },
];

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
        <Wrench size={11} className="text-zinc-400" />
        <span className="text-zinc-300">{message.name}</span>
        <span className="text-zinc-600">completed</span>
      </button>
      {open && (
        <pre className="mt-1.5 text-[11px] font-mono bg-white/[0.03] border border-white/[0.08] rounded-lg p-3 text-zinc-400 overflow-x-auto max-h-40">
          {message.content}
        </pre>
      )}
    </div>
  );
}

export default function TroyWorkbenchPage() {
  const shouldReduceMotion = useReducedMotion();
  const [threadId, setThreadId] = useState<string>("troy-session");
  const [selectedEmail, setSelectedEmail] = useState<string>(SCENARIO_PRESETS[0].email);
  const [hydratedEmail, setHydratedEmail] = useState<boolean>(false);

  useEffect(() => {
    const saved = typeof window !== "undefined" ? sessionStorage.getItem("troy_selected_email") : null;
    if (saved) {
      setSelectedEmail(saved);
    }
    setHydratedEmail(true);
  }, []);

  const handleSelectEmail = useCallback((email: string) => {
    setSelectedEmail(email);
    if (typeof window !== "undefined") {
      sessionStorage.setItem("troy_selected_email", email);
    }
  }, []);
  const [input, setInput] = useState<string>("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [activeTools, setActiveTools] = useState<string[]>([]);
  const [trace, setTrace] = useState<Array<Record<string, unknown>>>([]);
  const [interrupt, setInterrupt] = useState<InterruptPayload | null>(null);
  const [approvalNote, setApprovalNote] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(false);
  const [streamingText, setStreamingText] = useState<string>("");
  const [streamingStatus, setStreamingStatus] = useState<string>("");
  const [quickReplies, setQuickReplies] = useState<string[]>([]);
  const [conversationClosed, setConversationClosed] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const typingTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lastTypingSentRef = useRef<number>(0);
  const [health, setHealth] = useState<{ online: boolean; model: string }>({ online: false, model: "bionic" });

  const [inspectorOpen, setInspectorOpen] = useState<boolean>(false);
  const [crmUsers, setCrmUsers] = useState<CrmUser[]>([]);
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditItem[]>([]);
  const [domainRecords, setDomainRecords] = useState<CrmDomainRecords>({});
  const [pendingApprovals, setPendingApprovals] = useState<number>(0);
  const [inspectorTab, setInspectorTab] = useState<"crm" | "domains" | "memory" | "audit">("crm");

  const refreshInspector = useCallback(async () => {
    try {
      const [healthRes, usersRes, auditRes, ticketsRes, recordsRes] = await Promise.all([
        fetchHealth(),
        fetchCrmUsers(),
        fetchAuditLogs(),
        fetchTickets(),
        fetchCrmRecords(),
      ]);
      setHealth({ online: healthRes.status === "ok", model: healthRes.model });
      setCrmUsers(usersRes.users);
      setAuditLogs(auditRes.audit_logs);
      setPendingApprovals(ticketsRes.pending_approvals);
      setDomainRecords(recordsRes);
      if (selectedEmail) {
        const memRes = await fetchUserMemory(selectedEmail);
        setMemories(memRes.memories);
      }
    } catch {
      setHealth((prev) => ({ ...prev, online: false }));
    }
  }, [selectedEmail]);

  useEffect(() => {
    refreshInspector();
  }, [refreshInspector]);

  useEffect(() => {
    if (!hydratedEmail) return;
    const key = `troy_thread_${selectedEmail.toLowerCase()}`;
    const existing = typeof window !== "undefined" ? sessionStorage.getItem(key) : null;
    if (existing) {
      setThreadId(existing);
      fetchThread(existing)
        .then((data) => {
          setMessages(data.messages || []);
          setActiveTools(data.active_tools || []);
          setTrace(data.trace || []);
          setInterrupt(data.interrupt_payload || null);
          setConversationClosed(Boolean(data.conversation_closed));
        })
        .catch(() => {
          setMessages([]);
          setActiveTools([]);
          setTrace([]);
          setInterrupt(null);
          setConversationClosed(false);
        });
    } else {
      const fresh = `troy-${Date.now()}`;
      if (typeof window !== "undefined") sessionStorage.setItem(key, fresh);
      setThreadId(fresh);
      setMessages([]);
      setActiveTools([]);
      setTrace([]);
      setInterrupt(null);
      setQuickReplies([]);
      setConversationClosed(false);
    }
  }, [selectedEmail, hydratedEmail]);

  const activeUser = useMemo(
    () => crmUsers.find((u) => u.email.toLowerCase() === selectedEmail.toLowerCase()) || null,
    [crmUsers, selectedEmail]
  );

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingText, interrupt]);

  useEffect(() => {
    const trimmed = input.trim();
    if (!trimmed || loading) {
      if (typingTimeoutRef.current) clearTimeout(typingTimeoutRef.current);
      if (lastTypingSentRef.current > 0) {
        lastTypingSentRef.current = 0;
        sendTypingStatus(threadId, selectedEmail, false).catch(() => {});
      }
      return;
    }

    const now = Date.now();
    if (now - lastTypingSentRef.current > 1200) {
      lastTypingSentRef.current = now;
      sendTypingStatus(threadId, selectedEmail, true).catch(() => {});
    }

    if (typingTimeoutRef.current) clearTimeout(typingTimeoutRef.current);
    typingTimeoutRef.current = setTimeout(() => {
      lastTypingSentRef.current = 0;
      sendTypingStatus(threadId, selectedEmail, false).catch(() => {});
    }, 2500);

    return () => {
      if (typingTimeoutRef.current) clearTimeout(typingTimeoutRef.current);
    };
  }, [input, loading, threadId, selectedEmail]);

  useEffect(() => {
    if (messages.length === 0 || loading) return;
    const timer = setInterval(async () => {
      try {
        const latest = await fetchThread(threadId);
        if (latest.streaming_reply) {
          setStreamingText(latest.streaming_reply);
        } else {
          setStreamingText("");
        }
        if (
          latest.messages.length > messages.length ||
          (interrupt && !latest.interrupt_payload) ||
          Boolean(latest.conversation_closed) !== conversationClosed
        ) {
          setMessages(latest.messages);
          setActiveTools(latest.active_tools);
          setTrace(latest.trace);
          setInterrupt(latest.interrupt_payload);
          setConversationClosed(Boolean(latest.conversation_closed));
          if (latest.conversation_closed) setQuickReplies([]);
          await refreshInspector();
        }
      } catch {
        // Ignore transient poll errors
      }
    }, interrupt ? 1200 : 3000);
    return () => clearInterval(timer);
  }, [messages.length, loading, interrupt, conversationClosed, threadId, refreshInspector]);

  async function handleSend(customPrompt?: string, overrideEmail?: string) {
    const text = (customPrompt ?? input).trim();
    const targetEmail = overrideEmail ?? selectedEmail;
    if (!text || loading) return;
    setError(null);
    setLoading(true);
    setStreamingText("");
    setStreamingStatus("Classifying request...");
    setQuickReplies([]);
    if (!customPrompt) setInput("");

    setMessages((prev) => [...prev, { role: "human", content: text }]);
    try {
      await streamChat(threadId, text, targetEmail, {
        onStatus: (statusMsg) => setStreamingStatus(statusMsg),
        onToken: (token) => {
          setStreamingStatus("");
          setStreamingText((prev) => prev + token);
        },
        onDone: async (res) => {
          setMessages(res.messages);
          setActiveTools(res.active_tools);
          setTrace(res.trace);
          setInterrupt(res.interrupt_payload);
          setQuickReplies(res.suggestions || []);
          setConversationClosed(Boolean(res.conversation_closed));
          setStreamingText("");
          setStreamingStatus("");
          await refreshInspector();
        },
        onError: (detail) => {
          setError(detail);
        },
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reach Troy backend.");
    } finally {
      setStreamingText("");
      setStreamingStatus("");
      setLoading(false);
    }
  }

  async function handleApproval(approved: boolean) {
    if (loading) return;
    setError(null);
    setLoading(true);
    setStreamingText("");
    setStreamingStatus("Resuming...");
    try {
      await streamApproval(threadId, approved, approvalNote, {
        onStatus: (s) => setStreamingStatus(s),
        onToken: (token) => {
          setStreamingStatus("");
          setStreamingText((prev) => prev + token);
        },
        onDone: async (res) => {
          setMessages(res.messages);
          setActiveTools(res.active_tools);
          setTrace(res.trace);
          setInterrupt(res.interrupt_payload);
          setConversationClosed(Boolean(res.conversation_closed));
          setQuickReplies([]);
          setApprovalNote("");
          setStreamingText("");
          setStreamingStatus("");
          await refreshInspector();
        },
        onError: (detail) => setError(detail),
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval resume failed.");
    } finally {
      setStreamingText("");
      setStreamingStatus("");
      setLoading(false);
    }
  }

  async function handleResetSeed() {
    setError(null);
    try {
      await resetAndSeed();
      if (typeof window !== "undefined") {
        Object.keys(sessionStorage)
          .filter((k) => k.startsWith("troy_thread_"))
          .forEach((k) => sessionStorage.removeItem(k));
      }
      const fresh = `troy-${Date.now()}`;
      if (typeof window !== "undefined") {
        sessionStorage.setItem(`troy_thread_${selectedEmail.toLowerCase()}`, fresh);
      }
      setMessages([]);
      setActiveTools([]);
      setTrace([]);
      setInterrupt(null);
      setQuickReplies([]);
      setConversationClosed(false);
      setThreadId(fresh);
      await refreshInspector();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reset failed.");
    }
  }

  function handleNewThread() {
    const fresh = `troy-${Date.now()}`;
    if (typeof window !== "undefined") {
      sessionStorage.setItem(`troy_thread_${selectedEmail.toLowerCase()}`, fresh);
    }
    setThreadId(fresh);
    setMessages([]);
    setActiveTools([]);
    setTrace([]);
    setInterrupt(null);
    setQuickReplies([]);
    setConversationClosed(false);
    setError(null);
  }

  const transitionSpring = shouldReduceMotion
    ? { duration: 0 }
    : { type: "spring" as const, stiffness: 280, damping: 26 };

  const isEmpty = messages.length === 0;

  return (
    <div className="relative h-[100dvh] bg-[#050506] text-zinc-100 flex flex-col overflow-hidden">
      <SilkWaveBackground />

      <TopBar
        presets={SCENARIO_PRESETS}
        selectedEmail={selectedEmail}
        onSelectEmail={handleSelectEmail}
        inspectorOpen={inspectorOpen}
        onToggleInspector={() => setInspectorOpen((v) => !v)}
        onNewThread={handleNewThread}
        onResetSeed={handleResetSeed}
        activeToolsCount={activeTools.length}
        pendingApprovals={pendingApprovals}
      />

      <InspectorDrawer
        open={inspectorOpen}
        onClose={() => setInspectorOpen(false)}
        threadId={threadId}
        activeTools={activeTools}
        trace={trace}
        inspectorTab={inspectorTab}
        onTabChange={setInspectorTab}
        activeUser={activeUser}
        selectedEmail={selectedEmail}
        memories={memories}
        auditLogs={auditLogs}
        domainRecords={domainRecords}
      />

      {/* Main Centered Canvas */}
      <main className="relative z-10 flex-1 min-h-0 flex flex-col items-center justify-center px-4 pb-6 overflow-hidden">
        {isEmpty ? (
          /* Hero-First Centered Composer */
          <motion.div
            initial={shouldReduceMotion ? false : { opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={transitionSpring}
            className="w-full max-w-[680px] flex flex-col items-center text-center space-y-6"
          >
            <div className="space-y-2">
              <h1 className="text-3xl sm:text-4xl font-medium tracking-tight text-zinc-100">
                What can Troy resolve today?
              </h1>
              <p className="text-xs text-zinc-500">
                Choose a customer persona and describe the issue, or pick a scenario below.
              </p>
            </div>

            {/* Troy Gradient Smoked-Glass Composer Card */}
            <div className="relative w-full p-[1px] rounded-2xl bg-gradient-to-r from-white/40 via-zinc-300/30 to-zinc-500/35 shadow-[0_24px_80px_rgba(0,0,0,0.8)] overflow-hidden">
              {/* Perimeter-tracing white light dots (compact on top/bottom, full-height sweep on sides) */}
              {!shouldReduceMotion && (
                <>
                  <motion.span
                    aria-hidden="true"
                    className="pointer-events-none absolute top-0 left-0 h-[3px] w-16 rounded-full bg-gradient-to-r from-transparent via-white to-transparent shadow-[0_0_22px_5px_rgba(244,244,245,0.65)] blur-[0.4px]"
                    style={{ offsetPath: "inset(0 round 16px)" }}
                    initial={{ offsetDistance: "0%", scaleX: 0.45, opacity: 0.75 }}
                    animate={{
                      offsetDistance: "100%",
                      scaleX: [0.45, 2.8, 0.45, 2.8, 0.45],
                      opacity: [0.75, 1, 0.75, 1, 0.75],
                    }}
                    transition={{
                      offsetDistance: { duration: 18, repeat: Infinity, ease: "linear" },
                      scaleX: { duration: 18, repeat: Infinity, ease: "easeInOut", times: [0, 0.25, 0.5, 0.75, 1] },
                      opacity: { duration: 18, repeat: Infinity, ease: "easeInOut", times: [0, 0.25, 0.5, 0.75, 1] },
                    }}
                  />
                  <motion.span
                    aria-hidden="true"
                    className="pointer-events-none absolute top-0 left-0 h-[3px] w-16 rounded-full bg-gradient-to-r from-transparent via-white to-transparent shadow-[0_0_22px_5px_rgba(244,244,245,0.65)] blur-[0.4px]"
                    style={{ offsetPath: "inset(0 round 16px)" }}
                    initial={{ offsetDistance: "50%", scaleX: 0.45, opacity: 0.75 }}
                    animate={{
                      offsetDistance: "150%",
                      scaleX: [0.45, 2.8, 0.45, 2.8, 0.45],
                      opacity: [0.75, 1, 0.75, 1, 0.75],
                    }}
                    transition={{
                      offsetDistance: { duration: 18, repeat: Infinity, ease: "linear" },
                      scaleX: { duration: 18, repeat: Infinity, ease: "easeInOut", times: [0, 0.25, 0.5, 0.75, 1] },
                      opacity: { duration: 18, repeat: Infinity, ease: "easeInOut", times: [0, 0.25, 0.5, 0.75, 1] },
                    }}
                  />
                </>
              )}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  handleSend();
                }}
                className="relative w-full rounded-[15px] bg-[#09090b]/55 bg-gradient-to-br from-white/[0.08] via-zinc-300/[0.03] to-zinc-500/[0.06] backdrop-blur-xl p-3.5 text-left space-y-2"
              >
                {/* Borderless Textarea */}
                <textarea
                  rows={3}
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      handleSend();
                    }
                  }}
                  placeholder="Try: I cannot log into my account, it says locked."
                  className="w-full resize-none bg-transparent text-sm text-zinc-100 placeholder:text-zinc-300/80 focus:outline-none px-1 leading-relaxed"
                />

                {/* Bottom Action Bar */}
                <div className="flex items-center justify-end pt-1">
                  <button
                    type="submit"
                    aria-label="Send message"
                    disabled={loading || !input.trim()}
                    className="h-8 w-8 rounded-full bg-gradient-to-r from-white via-zinc-200 to-zinc-400 text-zinc-950 flex items-center justify-center hover:opacity-90 disabled:opacity-40 active:scale-[0.96] transition"
                  >
                    <ArrowUp size={16} weight="bold" />
                  </button>
                </div>
              </form>
            </div>

            {/* Quick-Action Pills below Composer (all 10 categories) */}
            <div className="flex flex-wrap items-center justify-center gap-2 pt-1 max-w-[720px]">
              {[
                { preset: SCENARIO_PRESETS[0], icon: LockKey },
                { preset: SCENARIO_PRESETS[9], icon: Key },
                { preset: SCENARIO_PRESETS[10], icon: Wrench },
                { preset: SCENARIO_PRESETS[11], icon: ShieldCheck },
                { preset: SCENARIO_PRESETS[12], icon: Wrench },
                { preset: SCENARIO_PRESETS[13], icon: UserCheck },
                { preset: SCENARIO_PRESETS[14], icon: ShieldWarning },
                { preset: SCENARIO_PRESETS[15], icon: ShieldWarning },
                { preset: SCENARIO_PRESETS[16], icon: ShieldCheck },
                { preset: SCENARIO_PRESETS[17], icon: UserCheck },
              ].map(({ preset, icon: Icon }) => (
                <button
                  key={preset.id}
                  onClick={() => handleSend(`I need help with ${preset.tag.toLowerCase()}`)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-white/[0.1] bg-black/45 backdrop-blur-md hover:bg-white/[0.1] hover:border-white/[0.2] text-xs text-zinc-300 active:scale-[0.98] transition"
                >
                  <Icon size={13} className="text-zinc-400" />
                  <span>{preset.tag}</span>
                </button>
              ))}
            </div>
          </motion.div>
        ) : (
          /* Active Conversation Canvas */
          <div className="w-full max-w-[760px] h-[calc(100dvh-96px)] max-h-[calc(100dvh-96px)] min-h-0 flex flex-col rounded-3xl border border-white/[0.12] bg-black/55 backdrop-blur-2xl shadow-[inset_0_1px_0_rgba(255,255,255,0.10),0_24px_80px_rgba(0,0,0,0.75)] p-4 sm:p-5 gap-3 overflow-hidden">
            <div className="flex-1 min-h-0 overflow-y-auto space-y-4 pr-1.5">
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
                        <div className="max-w-[78%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed bg-white/[0.08] border border-white/[0.1] text-zinc-100 backdrop-blur-md">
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
                      <div className="h-9 w-9 rounded-full overflow-hidden bg-black ring-1 ring-white/15 shrink-0 mt-0.5">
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
                    </motion.div>
                  );
                })}
              </AnimatePresence>

              {(loading || streamingText) && (
                <div className="flex items-start gap-3">
                  <div className="h-9 w-9 rounded-full overflow-hidden bg-black ring-1 ring-white/15 shrink-0 mt-0.5">
                    <img
                      src="/troy-pfp.gif"
                      alt="Troy"
                      className="h-full w-full object-cover scale-[1.85]"
                    />
                  </div>
                  <div className="flex-1 min-w-0">
                    {streamingText ? (
                      <MarkdownMessage content={streamingText} />
                    ) : (
                      <div className="space-y-2 pt-2">
                        <div className="inline-flex items-center gap-1.5" aria-label="Troy is thinking">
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
                        </div>
                        <div className="w-56 space-y-2">
                          <div className="h-2.5 w-24 rounded bg-white/10 animate-pulse" />
                          <div className="h-2.5 w-full rounded bg-white/[0.06] animate-pulse" />
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />

              {/* Inline HITL Approval Card */}
              <AnimatePresence>
                {interrupt && (
                  <motion.div
                    initial={shouldReduceMotion ? false : { opacity: 0, scale: 0.99, y: 6 }}
                    animate={{ opacity: 1, scale: 1, y: 0 }}
                    exit={{ opacity: 0, scale: 0.99 }}
                    transition={transitionSpring}
                    className="ml-9 rounded-2xl border border-white/[0.18] bg-white/[0.08] backdrop-blur-2xl shadow-[inset_0_1px_0_rgba(255,255,255,0.16),0_16px_40px_rgba(0,0,0,0.45)] p-4 space-y-3"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 text-zinc-100">
                        <LockKey size={15} weight="fill" className="text-zinc-200" />
                        <span className="text-xs font-semibold">Human Approval Required</span>
                      </div>
                      <span className="text-[11px] font-mono px-2 py-0.5 rounded-md bg-white/[0.10] border border-white/[0.16] text-zinc-100">
                        {interrupt.tool_name}
                      </span>
                    </div>
                    <p className="text-xs text-zinc-200 leading-relaxed">{interrupt.risk_reason}</p>
                    <pre className="text-[11px] font-mono bg-black/45 p-2.5 rounded-lg border border-white/[0.1] overflow-x-auto text-zinc-200">
                      {JSON.stringify(interrupt.args, null, 2)}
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
                        onClick={() => handleApproval(true)}
                        disabled={loading}
                        className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-white text-zinc-950 hover:bg-zinc-200 disabled:opacity-50 active:scale-[0.98] transition"
                      >
                        <CheckCircle size={14} weight="bold" />
                        Approve
                      </button>
                      <button
                        onClick={() => handleApproval(false)}
                        disabled={loading}
                        className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-rose-600 hover:bg-rose-500 text-white disabled:opacity-50 active:scale-[0.98] transition"
                      >
                        <XCircle size={14} weight="bold" />
                        Reject
                      </button>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>

              {error && (
                <div className="ml-9 rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
                  {error}
                </div>
              )}
            </div>

            {/* Conversation Ended Banner */}
            {conversationClosed && (
              <div className="rounded-2xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-2.5 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-xs text-emerald-200">
                  <CheckCircle size={15} weight="fill" className="shrink-0" />
                  <span>Issue resolved — conversation ended.</span>
                </div>
                <button
                  type="button"
                  onClick={handleNewThread}
                  className="px-2.5 py-1 rounded-lg bg-white text-zinc-950 text-[11px] font-semibold hover:bg-zinc-200 transition shrink-0"
                >
                  New Message
                </button>
              </div>
            )}

            {/* Dynamic Quick Chat Bubbles generated by Troy */}
            {!loading && !interrupt && !conversationClosed && quickReplies.length > 0 && (
              <div className="flex items-center gap-1.5 overflow-x-auto pb-0.5 no-scrollbar">
                {quickReplies.map((quickMsg) => (
                  <button
                    key={quickMsg}
                    type="button"
                    onClick={() => handleSend(quickMsg)}
                    className="shrink-0 px-3 py-1 rounded-full border border-white/[0.1] bg-white/[0.04] hover:bg-white/[0.1] hover:border-white/[0.2] text-[11px] text-zinc-300 active:scale-[0.98] transition"
                  >
                    {quickMsg}
                  </button>
                ))}
              </div>
            )}

            {/* Docked Troy Gradient Composer */}
            <div className="relative p-[1px] rounded-2xl bg-gradient-to-r from-white/40 via-zinc-300/30 to-zinc-500/35 shadow-[0_16px_50px_rgba(0,0,0,0.65)] overflow-hidden">
              {!shouldReduceMotion && (
                <>
                  <motion.span
                    aria-hidden="true"
                    className="pointer-events-none absolute top-0 left-0 h-[3px] w-16 rounded-full bg-gradient-to-r from-transparent via-white to-transparent shadow-[0_0_22px_5px_rgba(244,244,245,0.65)] blur-[0.4px]"
                    style={{ offsetPath: "inset(0 round 16px)" }}
                    initial={{ offsetDistance: "0%", scaleX: 0.45, opacity: 0.75 }}
                    animate={{
                      offsetDistance: "100%",
                      scaleX: [0.45, 2.8, 0.45, 2.8, 0.45],
                      opacity: [0.75, 1, 0.75, 1, 0.75],
                    }}
                    transition={{
                      offsetDistance: { duration: 18, repeat: Infinity, ease: "linear" },
                      scaleX: { duration: 18, repeat: Infinity, ease: "easeInOut", times: [0, 0.25, 0.5, 0.75, 1] },
                      opacity: { duration: 18, repeat: Infinity, ease: "easeInOut", times: [0, 0.25, 0.5, 0.75, 1] },
                    }}
                  />
                  <motion.span
                    aria-hidden="true"
                    className="pointer-events-none absolute top-0 left-0 h-[3px] w-16 rounded-full bg-gradient-to-r from-transparent via-white to-transparent shadow-[0_0_22px_5px_rgba(244,244,245,0.65)] blur-[0.4px]"
                    style={{ offsetPath: "inset(0 round 16px)" }}
                    initial={{ offsetDistance: "50%", scaleX: 0.45, opacity: 0.75 }}
                    animate={{
                      offsetDistance: "150%",
                      scaleX: [0.45, 2.8, 0.45, 2.8, 0.45],
                      opacity: [0.75, 1, 0.75, 1, 0.75],
                    }}
                    transition={{
                      offsetDistance: { duration: 18, repeat: Infinity, ease: "linear" },
                      scaleX: { duration: 18, repeat: Infinity, ease: "easeInOut", times: [0, 0.25, 0.5, 0.75, 1] },
                      opacity: { duration: 18, repeat: Infinity, ease: "easeInOut", times: [0, 0.25, 0.5, 0.75, 1] },
                    }}
                  />
                </>
              )}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  handleSend();
                }}
                className="relative rounded-[15px] bg-[#09090b]/55 bg-gradient-to-br from-white/[0.08] via-zinc-300/[0.03] to-zinc-500/[0.06] backdrop-blur-xl p-2.5 flex items-center gap-2"
              >
                <input
                  type="text"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  disabled={loading || !!interrupt || conversationClosed}
                  placeholder={
                    conversationClosed
                      ? "Issue resolved. Click New Message to start a new chat."
                      : interrupt
                      ? "Resolve pending approval above..."
                      : "Message Troy..."
                  }
                  className="flex-1 bg-transparent px-2.5 py-1.5 text-sm text-zinc-100 placeholder:text-zinc-300/80 disabled:opacity-50 focus:outline-none"
                />
                <button
                  type="submit"
                  aria-label="Send message"
                  disabled={loading || !!interrupt || conversationClosed || !input.trim()}
                  className="h-8 w-8 rounded-full bg-gradient-to-r from-white via-zinc-200 to-zinc-400 text-zinc-950 flex items-center justify-center hover:opacity-90 disabled:opacity-40 active:scale-[0.96] transition shrink-0"
                >
                  <ArrowUp size={16} weight="bold" />
                </button>
              </form>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
