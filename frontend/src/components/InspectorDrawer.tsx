"use client";

import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import {
  ClockCounterClockwise,
  Database,
  ShieldWarning,
  Wrench,
  X,
} from "@phosphor-icons/react";
import { AuditItem, CrmUser, MemoryItem } from "@/lib/api";

interface InspectorDrawerProps {
  open: boolean;
  onClose: () => void;
  threadId: string;
  activeTools: string[];
  trace: Array<Record<string, unknown>>;
  inspectorTab: "crm" | "memory" | "audit";
  onTabChange: (tab: "crm" | "memory" | "audit") => void;
  activeUser: CrmUser | null;
  selectedEmail: string;
  memories: MemoryItem[];
  auditLogs: AuditItem[];
}

function TraceTimelineRow({ step, isLast }: { step: Record<string, unknown>; isLast: boolean }) {
  const node = String(step.node || "step");
  const tool = step.tool ? String(step.tool) : null;
  const decision = step.decision ? String(step.decision) : null;
  const discovered = Array.isArray(step.discovered) ? step.discovered.map(String) : [];
  const toolCalls = Array.isArray(step.tool_calls) ? step.tool_calls.map(String) : [];

  const isActionNode = node === "tool_executor" || node === "approval_gate";

  return (
    <div className="relative flex gap-3 pb-3">
      {/* Vertical timeline rail */}
      <div className="flex flex-col items-center">
        <span
          className={`mt-1 h-2 w-2 rounded-full shrink-0 ${
            isActionNode
              ? "bg-[#F3CE7D] shadow-[0_0_8px_rgba(243,206,125,0.7)]"
              : "bg-zinc-600"
          }`}
        />
        {!isLast && <span className="w-[1px] flex-1 bg-white/[0.08] mt-1" />}
      </div>

      {/* Step content */}
      <div className="flex-1 min-w-0 flex items-start justify-between gap-2 pb-1">
        <div className="min-w-0 space-y-1">
          <div className="flex items-center gap-2 font-mono text-[11px]">
            <span className="text-zinc-200 font-medium">{node}</span>
            {tool && <span className="text-[#F3CE7D]">{tool}</span>}
            {step.iteration !== undefined && (
              <span className="text-zinc-600">#{String(step.iteration)}</span>
            )}
          </div>
          {discovered.length > 0 && (
            <div className="flex flex-wrap gap-1">
              {discovered.map((d) => (
                <span
                  key={d}
                  className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-[#D99A28]/15 text-[#FFE2D4] border border-[#D99A28]/30"
                >
                  +{d}
                </span>
              ))}
            </div>
          )}
          {toolCalls.length > 0 && (
            <div className="text-[11px] text-zinc-500 font-mono truncate">
              calling: {toolCalls.join(", ")}
            </div>
          )}
        </div>
        {decision && (
          <span
            className={`font-mono text-[10px] px-1.5 py-0.5 rounded shrink-0 ${
              decision === "approved"
                ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/25"
                : decision === "rejected"
                ? "bg-rose-500/15 text-rose-300 border border-rose-500/25"
                : "bg-white/[0.05] text-zinc-400 border border-white/[0.08]"
            }`}
          >
            {decision}
          </span>
        )}
      </div>
    </div>
  );
}

export function InspectorDrawer({
  open,
  onClose,
  threadId,
  activeTools,
  trace,
  inspectorTab,
  onTabChange,
  activeUser,
  selectedEmail,
  memories,
  auditLogs,
}: InspectorDrawerProps) {
  const shouldReduceMotion = useReducedMotion();

  return (
    <AnimatePresence>
      {open && (
        <motion.aside
          initial={shouldReduceMotion ? false : { x: 36, opacity: 0 }}
          animate={{ x: 0, opacity: 1 }}
          exit={shouldReduceMotion ? undefined : { x: 36, opacity: 0 }}
          transition={{ type: "spring", stiffness: 320, damping: 30 }}
          className="fixed top-14 right-0 bottom-0 z-30 w-full sm:w-[430px] border-l border-white/[0.12] bg-white/[0.05] backdrop-blur-2xl flex flex-col divide-y divide-white/[0.08] shadow-[inset_1px_0_0_rgba(255,255,255,0.08),-20px_0_60px_rgba(0,0,0,0.65)]"
        >
          {/* Drawer Header */}
          <div className="px-5 py-3.5 flex items-center justify-between gap-3">
            <div className="min-w-0">
              <h2 className="text-xs font-semibold tracking-tight text-[#FFE2D4]">
                Runtime Inspector
              </h2>
              <p className="text-[11px] font-mono text-zinc-500 truncate mt-0.5">
                {threadId}
              </p>
            </div>
            <button
              onClick={onClose}
              aria-label="Close Inspector"
              className="h-7 w-7 rounded-full border border-white/[0.08] bg-white/[0.04] flex items-center justify-center text-zinc-400 hover:text-zinc-100 hover:bg-white/[0.1] transition shrink-0"
            >
              <X size={13} weight="bold" />
            </button>
          </div>

          {/* Dynamic MCP Tools & Timeline Trace */}
          <div className="p-5 flex flex-col max-h-[43%] overflow-hidden">
            <div className="flex items-center justify-between mb-2.5">
              <div className="flex items-center gap-1.5 text-xs font-medium text-zinc-200">
                <Wrench size={13} className="text-[#F3CE7D]" />
                <span>Dynamic MCP Tools</span>
              </div>
              <span className="text-[11px] font-mono text-zinc-500 tabular-nums">
                {activeTools.length} loaded
              </span>
            </div>

            <div className="flex flex-wrap gap-1.5 mb-4">
              <span className="text-[11px] font-mono px-2 py-0.5 rounded-md bg-white/[0.03] text-zinc-400 border border-white/[0.08]">
                search_tools
              </span>
              {activeTools.map((t) => (
                <span
                  key={t}
                  className="text-[11px] font-mono px-2 py-0.5 rounded-md bg-[#D99A28]/15 text-[#FFE2D4] border border-[#F3CE7D]/30"
                >
                  {t}
                </span>
              ))}
            </div>

            <div className="text-[11px] font-medium text-zinc-500 mb-2.5">
              Execution Timeline
            </div>
            <div className="flex-1 overflow-y-auto pr-1">
              {trace.length === 0 ? (
                <p className="text-xs text-zinc-600">No execution steps yet.</p>
              ) : (
                trace.map((step, i) => (
                  <TraceTimelineRow key={i} step={step} isLast={i === trace.length - 1} />
                ))
              )}
            </div>
          </div>

          {/* Segmented Inspector Tabs + State */}
          <div className="p-5 flex-1 flex flex-col overflow-hidden">
            <div className="grid grid-cols-3 gap-1 p-1 rounded-xl bg-white/[0.03] border border-white/[0.07] mb-3.5">
              <button
                onClick={() => onTabChange("crm")}
                className={`inline-flex items-center justify-center gap-1.5 py-1.5 text-xs font-medium rounded-lg transition ${
                  inspectorTab === "crm"
                    ? "bg-gradient-to-r from-[#FFE2D4] via-[#F3CE7D] to-[#D99A28] text-[#211608] font-semibold"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                <Database size={13} />
                CRM
              </button>
              <button
                onClick={() => onTabChange("memory")}
                className={`inline-flex items-center justify-center gap-1.5 py-1.5 text-xs font-medium rounded-lg transition ${
                  inspectorTab === "memory"
                    ? "bg-gradient-to-r from-[#FFE2D4] via-[#F3CE7D] to-[#D99A28] text-[#211608] font-semibold"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                <ClockCounterClockwise size={13} />
                Memory ({memories.length})
              </button>
              <button
                onClick={() => onTabChange("audit")}
                className={`inline-flex items-center justify-center gap-1.5 py-1.5 text-xs font-medium rounded-lg transition ${
                  inspectorTab === "audit"
                    ? "bg-gradient-to-r from-[#FFE2D4] via-[#F3CE7D] to-[#D99A28] text-[#211608] font-semibold"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                <ShieldWarning size={13} />
                Audit ({auditLogs.length})
              </button>
            </div>

            <div className="flex-1 overflow-y-auto space-y-3 pr-1 text-xs">
              {inspectorTab === "crm" &&
                (activeUser ? (
                  <div className="space-y-3">
                    <div className="rounded-xl border border-white/[0.08] bg-white/[0.02] divide-y divide-white/[0.06]">
                      <div className="flex justify-between px-3.5 py-2.5">
                        <span className="text-zinc-500">Account</span>
                        <span className="font-mono text-zinc-100">{activeUser.name} ({activeUser.id})</span>
                      </div>
                      <div className="flex justify-between px-3.5 py-2.5">
                        <span className="text-zinc-500">Status</span>
                        <span className={`font-mono ${activeUser.status === "active" ? "text-emerald-400" : "text-[#F3CE7D]"}`}>
                          {activeUser.status}
                        </span>
                      </div>
                      <div className="flex justify-between px-3.5 py-2.5">
                        <span className="text-zinc-500">Role</span>
                        <span className="font-mono text-zinc-200">
                          {activeUser.role} · {activeUser.permissions.join(", ")}
                        </span>
                      </div>
                      <div className="flex justify-between px-3.5 py-2.5">
                        <span className="text-zinc-500">MFA</span>
                        <span className="font-mono text-zinc-300">
                          {activeUser.mfa_enabled ? "enabled" : "disabled"} ({activeUser.mfa_status})
                        </span>
                      </div>
                      {activeUser.lock_reason && (
                        <div className="px-3.5 py-2.5 text-rose-300 bg-rose-500/[0.06]">
                          <span className="text-zinc-500 mr-1.5">Lock:</span>
                          {activeUser.lock_reason}
                        </div>
                      )}
                      {activeUser.deletion_hold && (
                        <div className="px-3.5 py-2.5 text-[#F3CE7D] bg-[#D99A28]/[0.08]">
                          <span className="text-zinc-500 mr-1.5">Hold:</span>
                          {activeUser.deletion_hold_reason}
                        </div>
                      )}
                    </div>

                    {activeUser.otp_logs.length > 0 && (
                      <div className="space-y-1.5">
                        <div className="text-[11px] font-medium text-zinc-500">OTP Logs</div>
                        <div className="rounded-xl border border-white/[0.08] bg-white/[0.02] divide-y divide-white/[0.05]">
                          {activeUser.otp_logs.map((otp, i) => (
                            <div key={i} className="px-3.5 py-2 text-[11px] font-mono text-zinc-300 flex justify-between gap-2">
                              <span>{String(otp.channel)}</span>
                              <span className={otp.status === "delivered" ? "text-emerald-400" : "text-[#F3CE7D]"}>
                                {String(otp.status)}
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {activeUser.sessions.length > 0 && (
                      <div className="space-y-1.5">
                        <div className="text-[11px] font-medium text-zinc-500">Sessions</div>
                        <div className="rounded-xl border border-white/[0.08] bg-white/[0.02] divide-y divide-white/[0.05]">
                          {activeUser.sessions.map((s, i) => (
                            <div key={i} className="px-3.5 py-2 text-[11px] font-mono text-zinc-300 flex justify-between gap-2">
                              <span className="truncate">{String(s.ip_address)} ({String(s.location)})</span>
                              <span className={s.is_active ? "text-emerald-400" : "text-zinc-500"}>
                                {s.is_active ? "active" : "revoked"}
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                ) : (
                  <p className="text-zinc-500">Waiting for CRM state...</p>
                ))}

              {inspectorTab === "memory" &&
                (memories.length === 0 ? (
                  <p className="text-zinc-500">No memories recorded for {selectedEmail}.</p>
                ) : (
                  memories.map((mem) => (
                    <div key={mem.id} className="bg-white/[0.02] p-3 rounded-xl border border-white/[0.08] space-y-1">
                      <div className="text-[10px] text-zinc-500 font-mono">{mem.created_at}</div>
                      <p className="text-zinc-200 leading-relaxed">{mem.summary}</p>
                    </div>
                  ))
                ))}

              {inspectorTab === "audit" &&
                (auditLogs.length === 0 ? (
                  <p className="text-zinc-500">No audit records yet.</p>
                ) : (
                  auditLogs.map((a) => (
                    <div key={a.id} className="bg-white/[0.02] p-3 rounded-xl border border-white/[0.08] space-y-1">
                      <div className="flex justify-between font-mono text-[11px]">
                        <span className="text-[#FFE2D4]">{a.tool_name}</span>
                        <span
                          className={
                            a.approval_status === "approved"
                              ? "text-emerald-400"
                              : a.approval_status === "rejected"
                              ? "text-rose-400"
                              : "text-zinc-400"
                          }
                        >
                          {a.risk_tier} / {a.approval_status}
                        </span>
                      </div>
                      {a.operator_note && <p className="text-[#F3CE7D] text-[11px]">Note: {a.operator_note}</p>}
                    </div>
                  ))
                ))}
            </div>
          </div>
        </motion.aside>
      )}
    </AnimatePresence>
  );
}
