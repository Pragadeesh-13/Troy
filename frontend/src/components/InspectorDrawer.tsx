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

function TraceStepRow({ step }: { step: Record<string, unknown> }) {
  const node = String(step.node || "step");
  const tool = step.tool ? String(step.tool) : null;
  const decision = step.decision ? String(step.decision) : null;
  const discovered = Array.isArray(step.discovered) ? step.discovered.map(String) : [];
  const toolCalls = Array.isArray(step.tool_calls) ? step.tool_calls.map(String) : [];

  return (
    <div className="flex items-start justify-between gap-2 py-2 px-2.5 rounded-md bg-white/[0.03] border border-white/[0.07] text-[11px]">
      <div className="min-w-0 space-y-1">
        <div className="flex items-center gap-2 font-mono">
          <span className="text-zinc-200 font-medium">{node}</span>
          {tool && <span className="text-zinc-300">{tool}</span>}
          {step.iteration !== undefined && (
            <span className="text-zinc-600">#{String(step.iteration)}</span>
          )}
        </div>
        {discovered.length > 0 && (
          <div className="flex flex-wrap gap-1">
            {discovered.map((d) => (
              <span
                key={d}
                className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-white/[0.06] text-zinc-300 border border-white/[0.08]"
              >
                +{d}
              </span>
            ))}
          </div>
        )}
        {toolCalls.length > 0 && (
          <div className="text-zinc-500 font-mono truncate">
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
              : "bg-white/[0.06] text-zinc-400 border border-white/[0.08]"
          }`}
        >
          {decision}
        </span>
      )}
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
          initial={shouldReduceMotion ? false : { x: 32, opacity: 0 }}
          animate={{ x: 0, opacity: 1 }}
          exit={shouldReduceMotion ? undefined : { x: 32, opacity: 0 }}
          transition={{ type: "spring", stiffness: 320, damping: 30 }}
          className="fixed top-14 right-0 bottom-0 z-30 w-full sm:w-[420px] border-l border-white/[0.08] bg-[#0a0a0c]/95 backdrop-blur-xl flex flex-col divide-y divide-white/[0.08] shadow-2xl"
        >
          <div className="px-4 py-3 flex items-center justify-between">
            <div>
              <h2 className="text-xs font-semibold text-zinc-200">Runtime Inspector</h2>
              <p className="text-[11px] font-mono text-zinc-500">{threadId}</p>
            </div>
            <button
              onClick={onClose}
              aria-label="Close Inspector"
              className="p-1 rounded-md text-zinc-400 hover:text-zinc-100 hover:bg-white/[0.06] transition"
            >
              <X size={15} />
            </button>
          </div>

          {/* Dynamic Tools & Execution Trace */}
          <div className="p-4 flex flex-col max-h-[42%] overflow-hidden">
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-1.5 text-xs font-medium text-zinc-300">
                <Wrench size={13} className="text-zinc-400" />
                <span>Dynamic MCP Tools</span>
              </div>
              <span className="text-[11px] font-mono text-zinc-500 tabular-nums">
                {activeTools.length} loaded
              </span>
            </div>

            <div className="flex flex-wrap gap-1.5 mb-3">
              <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-white/[0.04] text-zinc-400 border border-white/[0.08]">
                search_tools
              </span>
              {activeTools.map((t) => (
                <span
                  key={t}
                  className="text-[11px] font-mono px-2 py-0.5 rounded bg-white/[0.08] text-zinc-200 border border-white/[0.12]"
                >
                  {t}
                </span>
              ))}
            </div>

            <div className="text-[11px] font-medium text-zinc-500 mb-1.5">
              Execution Trace
            </div>
            <div className="flex-1 overflow-y-auto space-y-1.5 pr-1">
              {trace.length === 0 ? (
                <p className="text-xs text-zinc-600">No steps yet.</p>
              ) : (
                trace.map((step, i) => <TraceStepRow key={i} step={step} />)
              )}
            </div>
          </div>

          {/* CRM, Memory & Audit */}
          <div className="p-4 flex-1 flex flex-col overflow-hidden">
            <div className="flex items-center gap-1 mb-3">
              <button
                onClick={() => onTabChange("crm")}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-medium rounded-md transition ${
                  inspectorTab === "crm"
                    ? "bg-white text-zinc-950"
                    : "text-zinc-400 hover:bg-white/[0.05] hover:text-zinc-200"
                }`}
              >
                <Database size={13} />
                CRM
              </button>
              <button
                onClick={() => onTabChange("memory")}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-medium rounded-md transition ${
                  inspectorTab === "memory"
                    ? "bg-white text-zinc-950"
                    : "text-zinc-400 hover:bg-white/[0.05] hover:text-zinc-200"
                }`}
              >
                <ClockCounterClockwise size={13} />
                Memory ({memories.length})
              </button>
              <button
                onClick={() => onTabChange("audit")}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-medium rounded-md transition ${
                  inspectorTab === "audit"
                    ? "bg-white text-zinc-950"
                    : "text-zinc-400 hover:bg-white/[0.05] hover:text-zinc-200"
                }`}
              >
                <ShieldWarning size={13} />
                Audit ({auditLogs.length})
              </button>
            </div>

            <div className="flex-1 overflow-y-auto space-y-2.5 pr-1 text-xs">
              {inspectorTab === "crm" &&
                (activeUser ? (
                  <div className="space-y-2.5">
                    <div className="rounded-md border border-white/[0.08] bg-white/[0.02] divide-y divide-white/[0.06]">
                      <div className="flex justify-between px-3 py-2">
                        <span className="text-zinc-500">Account</span>
                        <span className="font-mono text-zinc-200">{activeUser.name}</span>
                      </div>
                      <div className="flex justify-between px-3 py-2">
                        <span className="text-zinc-500">Status</span>
                        <span className={`font-mono ${activeUser.status === "active" ? "text-emerald-400" : "text-amber-300"}`}>
                          {activeUser.status}
                        </span>
                      </div>
                      <div className="flex justify-between px-3 py-2">
                        <span className="text-zinc-500">Role</span>
                        <span className="font-mono text-zinc-200">
                          {activeUser.role} ({activeUser.permissions.join(", ")})
                        </span>
                      </div>
                      <div className="flex justify-between px-3 py-2">
                        <span className="text-zinc-500">MFA</span>
                        <span className="font-mono text-zinc-300">
                          {activeUser.mfa_enabled ? "enabled" : "disabled"} ({activeUser.mfa_status})
                        </span>
                      </div>
                      {activeUser.lock_reason && (
                        <div className="px-3 py-2 text-rose-300 bg-rose-500/[0.06]">
                          <span className="text-zinc-500 mr-1.5">Lock:</span>
                          {activeUser.lock_reason}
                        </div>
                      )}
                    </div>
                  </div>
                ) : (
                  <p className="text-zinc-500">Waiting for CRM state...</p>
                ))}

              {inspectorTab === "memory" &&
                (memories.length === 0 ? (
                  <p className="text-zinc-500">No memories for {selectedEmail}.</p>
                ) : (
                  memories.map((mem) => (
                    <div key={mem.id} className="bg-white/[0.03] p-2.5 rounded-md border border-white/[0.07] space-y-1">
                      <div className="text-[10px] text-zinc-500 font-mono">{mem.created_at}</div>
                      <p className="text-zinc-200">{mem.summary}</p>
                    </div>
                  ))
                ))}

              {inspectorTab === "audit" &&
                (auditLogs.length === 0 ? (
                  <p className="text-zinc-500">No audit records yet.</p>
                ) : (
                  auditLogs.map((a) => (
                    <div key={a.id} className="bg-white/[0.03] p-2.5 rounded-md border border-white/[0.07] space-y-1">
                      <div className="flex justify-between font-mono text-[11px]">
                        <span className="text-zinc-200">{a.tool_name}</span>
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
                      {a.operator_note && <p className="text-amber-300 text-[11px]">Note: {a.operator_note}</p>}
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
