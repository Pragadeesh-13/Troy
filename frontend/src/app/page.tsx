"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import {
  ArrowUp,
  CheckCircle,
  Key,
  LockKey,
  ShieldCheck,
  ShieldWarning,
  UserCheck,
  Wrench,
} from "@phosphor-icons/react";
import {
  AuditItem,
  ChatMessage,
  ChatResponse,
  CrmDomainRecords,
  CrmUser,
  InterruptPayload,
  MemoryItem,
  fetchAuditLogs,
  fetchCrmRecords,
  fetchCrmUsers,
  fetchThread,
  fetchUserMemory,
  invalidateApiCache,
  resetAndSeed,
  sendTypingStatus,
  streamChat,
  triggerCustomerEvent,
} from "@/lib/api";
import { useThreadObserver } from "@/lib/useThreadObserver";
import { InspectorDrawer } from "@/components/InspectorDrawer";
import { MessageActions } from "@/components/MessageActions";
import { MarkdownMessage } from "@/components/MarkdownMessage";
import { SilkWaveBackground } from "@/components/SilkWaveBackground";
import { ActivityHistory } from "@/components/ActivityHistory";
import { activitiesAfterResponse, finishActivity, restoreActivity, startActivity, type ActivityStep } from "@/lib/activity-history";
import { ThinkingIndicator } from "@/components/ThinkingIndicator";
import { TopBar } from "@/components/TopBar";

import { useSession } from "@/components/AuthGate";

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

export default function TroyWorkbenchPage() {
  const session = useSession();
  const shouldReduceMotion = useReducedMotion();
  const [threadId, setThreadId] = useState<string>("troy-session");
  const [selectedEmail, setSelectedEmail] = useState<string>(session?.email || "");
  const [hydratedEmail, setHydratedEmail] = useState<boolean>(false);

  useEffect(() => {
    const saved = session?.email;
    if (saved) {
      setSelectedEmail(saved);
    }
    setHydratedEmail(true);
  }, [session?.email]);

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
  const [reviewState, setReviewState] = useState<ChatResponse["review_state"]>(null);
  const [interrupt, setInterrupt] = useState<InterruptPayload | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [observerEnabled, setObserverEnabled] = useState<boolean>(false);
  const [streamingText, setStreamingText] = useState<string>("");
  const [activityHistories, setActivityHistories] = useState<Record<string, ActivityStep[]>>({});
  const [activityLoaded, setActivityLoaded] = useState(false);

  useEffect(() => {
    try {
      const saved = JSON.parse(sessionStorage.getItem("troy_activity_history") || "{}");
      if (saved && typeof saved === "object" && !Array.isArray(saved)) {
        setActivityHistories(Object.fromEntries(Object.entries(saved).map(([key, value]) => [key, restoreActivity(value)])));
      }
    } catch { /* Activity still works when browser storage is unavailable. */ }
    setActivityLoaded(true);
  }, []);

  useEffect(() => {
    if (!activityLoaded) return;
    try { sessionStorage.setItem("troy_activity_history", JSON.stringify(activityHistories)); } catch { /* Keep in memory. */ }
  }, [activityHistories, activityLoaded]);
  const [quickReplies, setQuickReplies] = useState<string[]>([]);
  const [pendingCustomerAction, setPendingCustomerAction] = useState<ChatResponse["pending_customer_action"]>(null);
  const [troyPaused, setTroyPaused] = useState(false);
  const [triggeringEvent, setTriggeringEvent] = useState(false);
  const [ticketClosed, setTicketClosed] = useState(false);
  const [conversationClosed, setConversationClosed] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const messagesViewportRef = useRef<HTMLDivElement | null>(null);
  const followMessagesRef = useRef(true);
  const responseControllerRef = useRef<AbortController | null>(null);
  const typingTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const typingActiveRef = useRef<{ key: string; threadId: string; email: string } | null>(null);
  const streamingRef = useRef(false);
  const streamMessageIdRef = useRef<string | undefined>(undefined);
  const inspectorDirtyRef = useRef(false);
  const ownTurnCompletedAtRef = useRef(0);

  const [inspectorOpen, setInspectorOpen] = useState<boolean>(false);
  const [crmUsers, setCrmUsers] = useState<CrmUser[]>([]);
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditItem[]>([]);
  const [domainRecords, setDomainRecords] = useState<CrmDomainRecords>({});
  const [inspectorTab, setInspectorTab] = useState<"crm" | "domains" | "memory" | "audit">("crm");

  const loadInspectorData = useCallback(async (force = false) => {
    try {
      if (inspectorTab === "crm") {
        const usersRes = await fetchCrmUsers({ fresh: force });
        setCrmUsers(usersRes.users);
      } else if (inspectorTab === "domains") {
        setDomainRecords(await fetchCrmRecords({ fresh: force }));
      } else if (inspectorTab === "memory") {
        if (!selectedEmail) {
          setMemories([]);
          return;
        }
        const memRes = await fetchUserMemory(selectedEmail, { fresh: force });
        setMemories(memRes.memories);
      } else if (inspectorTab === "audit") {
        const auditRes = await fetchAuditLogs({ fresh: force });
        setAuditLogs(auditRes.audit_logs);
      }
    } catch {
      // Inspector data is supplementary; keep any previously loaded values.
    }
  }, [inspectorTab, selectedEmail]);

  useEffect(() => {
    if (!inspectorOpen) return;
    const force = inspectorDirtyRef.current;
    inspectorDirtyRef.current = false;
    void loadInspectorData(force);
  }, [inspectorOpen, loadInspectorData]);

  const refreshOpenInspector = useCallback(() => {
    invalidateApiCache("/api/crm");
    invalidateApiCache("/api/memory");
    invalidateApiCache("/api/audit");
    inspectorDirtyRef.current = true;
    if (!inspectorOpen) return;
    inspectorDirtyRef.current = false;
    void loadInspectorData(true);
  }, [inspectorOpen, loadInspectorData]);

  useEffect(() => {
    if (!hydratedEmail) return;
    const key = `troy_thread_${selectedEmail.toLowerCase()}`;
    const existing = typeof window !== "undefined" ? sessionStorage.getItem(key) : null;
    if (existing) {
      setThreadId(existing);
      fetchThread(existing)
        .then((data) => {
          setReviewState(data.review_state || null);
          setMessages(data.messages || []);
          setActiveTools(data.active_tools || []);
          setTrace(data.trace || []);
          setInterrupt(data.interrupt_payload || null);
          setPendingCustomerAction(data.pending_customer_action || null);
          setTroyPaused(Boolean(data.troy_paused));
          setConversationClosed(Boolean(data.conversation_closed));
          setTicketClosed(data.ticket_status === "closed");
          setObserverEnabled((data.messages || []).length > 0);
        })
        .catch(() => {
          setMessages([]);
          setActiveTools([]);
          setTrace([]);
          setReviewState(null);
          setInterrupt(null);
          setConversationClosed(false);
          setObserverEnabled(false);
        });
    } else {
      const fresh = `troy-${Date.now()}`;
      if (typeof window !== "undefined") sessionStorage.setItem(key, fresh);
      setThreadId(fresh);
      setMessages([]);
      setActiveTools([]);
      setTrace([]);
      setReviewState(null);
      setInterrupt(null);
      setQuickReplies([]);
      setConversationClosed(false);
      setObserverEnabled(false);
    }
  }, [selectedEmail, hydratedEmail]);

  const activeUser = useMemo(
    () => crmUsers.find((u) => u.email.toLowerCase() === selectedEmail.toLowerCase()) || null,
    [crmUsers, selectedEmail]
  );

  useEffect(() => {
    const viewport = messagesViewportRef.current;
    if (viewport && followMessagesRef.current) {
      viewport.scrollTo({ top: viewport.scrollHeight, behavior: "auto" });
    }
  }, [messages, streamingText, interrupt, activityHistories, quickReplies, loading, conversationClosed]);

  useEffect(() => {
    const trimmed = input.trim();
    const key = `${threadId}\u0000${selectedEmail}`;
    const shouldType = Boolean(trimmed) && !loading && !interrupt && !conversationClosed;
    const active = typingActiveRef.current;
    if (active && active.key !== key) {
      typingActiveRef.current = null;
      sendTypingStatus(active.threadId, active.email, false).catch(() => {});
    }
    if (!shouldType) {
      if (typingTimeoutRef.current) clearTimeout(typingTimeoutRef.current);
      if (typingActiveRef.current) {
        const current = typingActiveRef.current;
        typingActiveRef.current = null;
        sendTypingStatus(current.threadId, current.email, false).catch(() => {});
      }
      return;
    }

    // Send one "started typing" event per burst; the backend keeps is_typing=true until
    // the idle timer or send clears it, instead of re-posting every ~1s while typing.
    if (!typingActiveRef.current) {
      typingActiveRef.current = { key, threadId, email: selectedEmail };
      sendTypingStatus(threadId, selectedEmail, true).catch(() => {});
    }

    if (typingTimeoutRef.current) clearTimeout(typingTimeoutRef.current);
    typingTimeoutRef.current = setTimeout(() => {
      if (typingActiveRef.current) {
        const current = typingActiveRef.current;
        typingActiveRef.current = null;
        sendTypingStatus(current.threadId, current.email, false).catch(() => {});
      }
    }, 3000);

    return () => {
      if (typingTimeoutRef.current) clearTimeout(typingTimeoutRef.current);
    };
  }, [input, loading, threadId, selectedEmail, interrupt, conversationClosed]);

  useEffect(() => {
    const clearTypingOnPageHide = () => {
      if (typingTimeoutRef.current) {
        clearTimeout(typingTimeoutRef.current);
        typingTimeoutRef.current = null;
      }
      const active = typingActiveRef.current;
      if (!active) return;
      typingActiveRef.current = null;
      sendTypingStatus(active.threadId, active.email, false, { keepalive: true }).catch(() => {});
    };
    window.addEventListener("pagehide", clearTypingOnPageHide);
    return () => {
      window.removeEventListener("pagehide", clearTypingOnPageHide);
      clearTypingOnPageHide();
    };
  }, []);

  const applyObserverSnapshot = useCallback((latest: ChatResponse) => {
    setReviewState(latest.review_state || null);
    setMessages(latest.messages || []);
    setActiveTools(latest.active_tools || []);
    setTrace(latest.trace || []);
    setInterrupt(latest.interrupt_payload || null);
    setPendingCustomerAction(latest.pending_customer_action || null);
    setTroyPaused(Boolean(latest.troy_paused));
    setConversationClosed(Boolean(latest.conversation_closed));
    setTicketClosed(latest.ticket_status === "closed");
    setStreamingText(latest.streaming_reply || "");
    streamMessageIdRef.current = latest.streaming_message_id || undefined;
    if (latest.conversation_closed) setQuickReplies([]);
    // Our own streaming turn already refreshed the inspector in onDone.
    if (Date.now() - ownTurnCompletedAtRef.current < 1500) {
      ownTurnCompletedAtRef.current = 0;
    } else {
      refreshOpenInspector();
    }
  }, [refreshOpenInspector]);

  useThreadObserver(threadId, {
    enabled: observerEnabled,
    fallbackIntervalMs: 5000,
    onSnapshot: (latest) => {
      if (streamingRef.current) return;
      applyObserverSnapshot(latest);
    },
    onToken: (token, messageId) => {
      if (streamingRef.current) return;
      if (messageId && messageId !== streamMessageIdRef.current) {
        streamMessageIdRef.current = messageId;
        setStreamingText(token);
      } else {
        setStreamingText((previous) => previous + token);
      }
    },
  });

  async function handleSend(customPrompt?: string, overrideEmail?: string) {
    const text = (customPrompt ?? input).trim();
    const targetEmail = overrideEmail ?? selectedEmail;
    if (!text || loading) return;
    if (typingTimeoutRef.current) {
      clearTimeout(typingTimeoutRef.current);
      typingTimeoutRef.current = null;
    }
    // The stream endpoint clears is_typing itself; empty this ref to avoid a redundant POST.
    typingActiveRef.current = null;
    setError(null);
    setReviewState(null);
    followMessagesRef.current = true;
    const controller = new AbortController();
    responseControllerRef.current = controller;
    setLoading(true);
    streamingRef.current = true;
    streamMessageIdRef.current = undefined;
    setStreamingText("");
    const turn = messages.filter(message => message.role === "human").length + 1;
    let receivedTokens = false;
    let completedStream = false;
    let responseCount = 0;
    let currentMessageId: string | undefined;
    const updateActivity = (update: (steps: ActivityStep[]) => ActivityStep[]) => {
      setActivityHistories(previous => ({ ...previous, [threadId]: update(previous[threadId] || []) }));
    };
    if (!troyPaused) {
      updateActivity(steps => startActivity(steps, turn, "Thinking"));
    }
    setQuickReplies([]);
    if (!customPrompt) setInput("");

    setMessages((prev) => [...prev, { role: "human", content: text }]);
    try {
      await streamChat(threadId, text, targetEmail, {
        onStatus: (statusMsg) => {
          receivedTokens = false;
          updateActivity(steps => startActivity(steps, turn, statusMsg, responseCount));
        },
        onToken: (token, messageId) => {
          if (!receivedTokens) {
            updateActivity(steps => finishActivity(steps));
            receivedTokens = true;
          }
          const id = messageId || currentMessageId || `stream-${threadId}-${turn}-${responseCount}`;
          if (id !== currentMessageId) {
            currentMessageId = id;
            responseCount += 1;
          }
          setMessages(previous => {
            const index = previous.findIndex(message => message.id === id);
            if (index < 0) return [...previous, { id, role: "ai", content: token }];
            return previous.map((message, i) => i === index ? { ...message, content: message.content + token } : message);
          });
        },
        onDone: async (res) => {
          completedStream = true;
          ownTurnCompletedAtRef.current = Date.now();
          setObserverEnabled(true);
          setReviewState(res.review_state || null);
          setMessages(res.messages);
          setActiveTools(res.active_tools);
          setTrace(res.trace);
          setInterrupt(res.interrupt_payload);
          setPendingCustomerAction(res.pending_customer_action || null);
          setTroyPaused(Boolean(res.troy_paused));
          setQuickReplies(res.suggestions || []);
          setConversationClosed(Boolean(res.conversation_closed));
          setTicketClosed(res.ticket_status === "closed");
          setStreamingText("");
          streamMessageIdRef.current = undefined;
          updateActivity(steps => finishActivity(steps));
          refreshOpenInspector();
        },
        onError: (detail) => {
          updateActivity(steps => finishActivity(steps, "failed"));
          setError(detail);
        },
      }, controller.signal);
    } catch (err) {
      if (!controller.signal.aborted) {
        updateActivity(steps => finishActivity(steps, "failed"));
        setError(err instanceof Error ? err.message : "Failed to reach Troy backend.");
        // If the stream request never reached the backend, clear any typing flag started before send.
        sendTypingStatus(threadId, targetEmail, false, { keepalive: true }).catch(() => {});
      }
    } finally {
      setStreamingText("");
      streamMessageIdRef.current = undefined;
      updateActivity(steps => finishActivity(steps, "interrupted"));
      if (responseControllerRef.current === controller) responseControllerRef.current = null;
      streamingRef.current = false;
      if (!completedStream && !controller.signal.aborted) {
        // Recover durable state once after a failed stream because observer snapshots were gated during it.
        fetchThread(threadId, { fresh: true }).then(applyObserverSnapshot).catch(() => {});
      }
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
      setReviewState(null);
      setInterrupt(null);
      setPendingCustomerAction(null);
      setTroyPaused(false);
      setQuickReplies([]);
      setConversationClosed(false);
      setThreadId(fresh);
      setObserverEnabled(false);
      refreshOpenInspector();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reset failed.");
    }
  }

  async function handleSimulateCustomerAction() {
    if (!pendingCustomerAction || triggeringEvent || loading) return;
    setError(null);
    setTriggeringEvent(true);
    try {
      const updated = await triggerCustomerEvent(threadId, "password_reset_completed");
      setMessages(updated.messages);
      setPendingCustomerAction(updated.pending_customer_action || null);
      setConversationClosed(Boolean(updated.conversation_closed));
      setTicketClosed(updated.ticket_status === "closed");
      setQuickReplies(["Yes, I reset my password and I'm back in!", "I'm still having trouble logging in"]);
      refreshOpenInspector();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send customer event.");
    } finally {
      setTriggeringEvent(false);
    }
  }

  function handleNewThread() {
    const fresh = `troy-${Date.now()}`;
    if (typeof window !== "undefined") {
      sessionStorage.setItem(`troy_thread_${selectedEmail.toLowerCase()}`, fresh);
    }
    setThreadId(fresh);
    setInput("");
    setStreamingText("");
    setObserverEnabled(false);
    setMessages([]);
    setActiveTools([]);
    setTrace([]);
    setReviewState(null);
    setInterrupt(null);
    setPendingCustomerAction(null);
    setQuickReplies([]);
    setConversationClosed(false);
    setError(null);
  }

  const transitionSpring = shouldReduceMotion
    ? { duration: 0 }
    : { type: "spring" as const, stiffness: 280, damping: 26 };

  const messageMeta = useMemo(() => {
    let lastHumanIndex = -1;
    for (let i = messages.length - 1; i >= 0; i -= 1) {
      if (messages[i].role === "human") {
        lastHumanIndex = i;
        break;
      }
    }
    let turn = 0;
    let responseNumber = 0;
    return messages.map((message, idx) => {
      if (message.role === "human") {
        turn += 1;
        responseNumber = 0;
        return { turn, responseNumber: 0, streaming: false };
      }
      if (message.role === "ai" && message.content) responseNumber += 1;
      return { turn, responseNumber, streaming: loading && idx > lastHumanIndex };
    });
  }, [messages, loading]);

  const isEmpty = messages.length === 0;

  return (
    <div className="relative h-[100dvh] bg-[#050506] text-zinc-100 flex flex-col overflow-hidden">
      <SilkWaveBackground />

      <TopBar onNewChat={isEmpty ? undefined : handleNewThread} newChatDisabled={loading} />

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
              <h1 className="text-3xl sm:text-4xl font-medium tracking-tight text-troy-text">
                What can Troy resolve today?
              </h1>
            </div>

            {/* Troy Smoked-Glass Composer Card */}
            <div className="relative w-full rounded-2xl shadow-[0_24px_80px_rgba(0,0,0,0.8)] overflow-hidden">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  handleSend();
                }}
                className="relative w-full rounded-[15px] bg-troy-navy/90 backdrop-blur-xl p-3.5 text-left space-y-2"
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
                  className="w-full resize-none bg-transparent text-sm text-troy-text placeholder:text-troy-muted focus:outline-none px-1 leading-relaxed"
                />

                {/* Bottom Action Bar */}
                <div className="flex items-center justify-end pt-1">
                  <button
                    type="submit"
                    aria-label="Send message"
                    disabled={loading || !input.trim()}
                    className="h-8 w-8 rounded-full bg-troy-peach text-troy-navy flex items-center justify-center hover:bg-[#ffd5be] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-troy-peach disabled:opacity-50 active:scale-[0.96] transition"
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
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-troy-muted/20 bg-troy-navy/90 backdrop-blur-md hover:bg-troy-peach hover:border-troy-peach hover:text-troy-navy focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-troy-peach text-xs text-troy-muted active:scale-[0.98] transition"
                >
                  <Icon size={13} className="text-current" />
                  <span>{preset.tag}</span>
                </button>
              ))}
            </div>
          </motion.div>
        ) : (
          /* Active Conversation Canvas */
          <div className="w-full max-w-[760px] min-h-0 flex-1 grid grid-rows-[minmax(0,1fr)_auto] rounded-3xl border border-white/[0.12] bg-black/55 backdrop-blur-2xl shadow-[inset_0_1px_0_rgba(255,255,255,0.10),0_24px_80px_rgba(0,0,0,0.75)] p-4 sm:p-5 gap-3 overflow-hidden">
            <div ref={messagesViewportRef} onScroll={event => {
              const viewport = event.currentTarget;
              followMessagesRef.current = viewport.scrollHeight - viewport.scrollTop - viewport.clientHeight < 80;
            }} className="min-h-0 overflow-y-auto overscroll-contain space-y-4 pr-1.5 [overflow-anchor:none]">
              <AnimatePresence initial={false}>
                {messages.map((m, idx) => {
                  if (m.role === "tool") {
                    return null;
                  }
                  const { turn, responseNumber, streaming } = messageMeta[idx];
                  const isHuman = m.role === "human";
                  if (isHuman) {
                    return (
                      <motion.div
                        key={idx}
                        initial={shouldReduceMotion ? false : { opacity: 0, y: 6 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={transitionSpring}
                        className="space-y-3"
                      >
                        <div className="flex justify-end">
                        <div className="max-w-[78%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed bg-white/[0.08] border border-white/[0.1] text-zinc-100 backdrop-blur-md">
                          <p className="whitespace-pre-wrap">{m.content}</p>
                        </div>
                        </div>
                        <ActivityHistory steps={activitiesAfterResponse(activityHistories[threadId] || [], turn, 0)} />
                      </motion.div>
                    );
                  }
                  if (!m.content) {
                    return null;
                  }
                  return (
                    <motion.div
                      key={idx}
                      initial={shouldReduceMotion ? false : { opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={transitionSpring}
                      className="flex items-start gap-3"
                    >
                      <div className="flex-1 min-w-0">
                        <MarkdownMessage content={m.content} />
                        <MessageActions key={`${threadId}-${idx}`} content={m.content} threadId={threadId} messageIndex={idx} streaming={streaming} />
                        <div className="mt-3">
                          <ActivityHistory steps={activitiesAfterResponse(activityHistories[threadId] || [], turn, responseNumber)} />
                        </div>
                      </div>
                    </motion.div>
                  );
                })}
              </AnimatePresence>

              {(loading || streamingText) && (
                <div className="flex items-start gap-3">
                  <div className="flex-1 min-w-0 space-y-2.5">
                    {streamingText && <MarkdownMessage content={streamingText} />}
                  </div>
                </div>
              )}


              {/* Customer-facing Pending Support Review Banner (operators approve in /support) */}
              <AnimatePresence>
                {(interrupt || reviewState) && (
                  <motion.div
                    initial={shouldReduceMotion ? false : { opacity: 0, scale: 0.99, y: 6 }}
                    animate={{ opacity: 1, scale: 1, y: 0 }}
                    exit={{ opacity: 0, scale: 0.99 }}
                    transition={transitionSpring}
                    className="rounded-2xl border border-troy-peach/25 bg-troy-navy/80 backdrop-blur-2xl shadow-[inset_0_1px_0_rgba(255,255,255,0.12),0_12px_32px_rgba(0,0,0,0.35)] p-4 space-y-2 text-sm leading-relaxed"
                  >
                    {reviewState ? (
                      reviewState.status === "running" ? (
                        <ThinkingIndicator label={reviewState.label} icon={LockKey} />
                      ) : (
                        <div role="status" className="flex items-center gap-2 text-troy-muted">
                          {reviewState.status === "completed" ? <CheckCircle size={16} aria-hidden="true" /> : <ShieldWarning size={16} aria-hidden="true" />}
                          {reviewState.label}
                        </div>
                      )
                    ) : <ThinkingIndicator label="Pending Support Specialist Review" icon={LockKey} />}
                    <p className="text-zinc-200">
                      {reviewState
                        ? reviewState.status === "running"
                          ? "Your support specialist has reviewed this request. Troy is processing the decision."
                          : reviewState.status === "completed"
                            ? "The approved action has been completed."
                            : "Please check the support response below for next steps."
                        : "This request requires human verification before execution. A support specialist is reviewing your case and this chat will update automatically once approved."}
                    </p>
                  </motion.div>
                )}
              </AnimatePresence>

              {error && (
                <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
                  {error}
                </div>
              )}
            </div>

            <div className="min-w-0 space-y-3">
            {/* Conversation Ended Banner */}
            {conversationClosed && (
              <div className="rounded-2xl bg-[#39FF88] px-4 py-2.5 flex items-center gap-2 text-xs font-bold text-[#062012] shadow-[0_6px_24px_rgba(57,255,136,0.28)]">
                <CheckCircle size={15} weight="fill" className="shrink-0" />
                <span>{ticketClosed ? "Conversation closed" : "Issue resolved"} — conversation ended.</span>
              </div>
            )}

            {/* Minimal Human Takeover Indicator */}
            {troyPaused && !conversationClosed && (
              <div className="inline-flex items-center gap-2 rounded-full border border-troy-peach/25 bg-troy-navy/85 px-3 py-1 text-[11px] text-troy-muted w-fit">
                <UserCheck size={13} className="text-troy-peach shrink-0" />
                <span>You&apos;re now chatting directly with a support specialist.</span>
              </div>
            )}

            {/* Minimal Simulated CRM Action Pill */}
            {pendingCustomerAction && !loading && !interrupt && !conversationClosed && (
              <div className="flex items-center">
                <button
                  type="button"
                  disabled={triggeringEvent}
                  onClick={handleSimulateCustomerAction}
                  title={pendingCustomerAction.description}
                  className="inline-flex items-center gap-1.5 rounded-full border border-troy-peach/30 bg-troy-peach/10 px-3 py-1 text-[11px] font-medium text-troy-peach hover:bg-troy-peach hover:text-troy-navy disabled:opacity-50 active:scale-[0.98] transition"
                >
                  <Key size={12} />
                  <span>{triggeringEvent ? "Updating..." : pendingCustomerAction.label}</span>
                </button>
              </div>
            )}

            {/* Dynamic Quick Chat Bubbles generated by Troy */}
            {!loading && !interrupt && !conversationClosed && quickReplies.length > 0 && (
              <div role="group" aria-label="Suggested replies" className="flex shrink-0 flex-wrap items-start gap-2">
                {quickReplies.map((quickMsg) => (
                  <button
                    key={quickMsg}
                    type="button"
                    onClick={() => handleSend(quickMsg)}
                    className="max-w-full whitespace-normal break-words text-left px-3 py-1.5 rounded-2xl border border-troy-muted/20 bg-troy-navy/90 hover:bg-troy-peach hover:border-troy-peach hover:text-troy-navy focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-troy-peach text-[11px] text-troy-muted active:scale-[0.98] transition"
                  >
                    {quickMsg}
                  </button>
                ))}
              </div>
            )}

            {/* Docked Troy Composer */}
            <div className="relative rounded-2xl shadow-[0_16px_50px_rgba(0,0,0,0.65)] overflow-hidden">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  handleSend();
                }}
                className="relative rounded-[15px] bg-troy-navy/90 backdrop-blur-xl p-2.5 flex items-center gap-2"
              >
                <input
                  type="text"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  disabled={loading || !!interrupt || conversationClosed}
                  placeholder={
                    conversationClosed
                      ? `${ticketClosed ? "Conversation closed" : "Issue resolved"}. Start a new chat to continue.`
                      : interrupt
                      ? "Awaiting support specialist review..."
                      : "Message Troy..."
                  }
                  className="flex-1 bg-transparent px-2.5 py-1.5 text-sm text-troy-text placeholder:text-troy-muted disabled:opacity-50 focus:outline-none"
                />
                <button
                  type={loading ? "button" : "submit"}
                  aria-label={loading ? "Stop response" : "Send message"}
                  title={loading ? "Stop response" : "Send message"}
                  onClick={() => { if (loading) responseControllerRef.current?.abort(); }}
                  disabled={!loading && (!!interrupt || conversationClosed || !input.trim())}
                  className="cursor-pointer disabled:cursor-default h-8 w-8 rounded-full bg-troy-peach text-troy-navy flex items-center justify-center hover:bg-[#ffd5be] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-troy-peach disabled:opacity-50 active:scale-[0.96] transition shrink-0"
                >
                  {loading ? <span aria-hidden="true" className="h-3 w-3 rounded-[2px] bg-black" /> : <ArrowUp size={16} weight="bold" />}
                </button>
              </form>
            </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
