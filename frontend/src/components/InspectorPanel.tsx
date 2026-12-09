"use client";

import { ClockCounterClockwise, Database, ShieldWarning, Wrench } from "@phosphor-icons/react";
import { AuditItem, CrmUser, MemoryItem } from "@/lib/api";

interface InspectorPanelProps {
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
    <div className="flex items-start justify-between gap-2 py-2 px-2.5 rounded-md bg-white/[0.02] border border-white/[0.06] text-[11px]">
      <div className="min-w-0 space-y-1">
        <div className="flex items-center gap-2 font-mono">
          <span className="text-zinc-200 font-medium">{node}</span>
          {tool && <span className="text-violet-400 font-medium">{tool}</span>}
          {step.iteration !== undefined && (
            <span className="text-zinc-600">#{String(step.iteration)}</span>
          )}
        </div>
        {discovered.length > 0 && (
          <div className="flex flex-wrap gap-1">
            {discovered.map((d) => (
              <span key={d} className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-violet-500/10 text-violet-300 border border-violet-500/20">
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
              : "bg-zinc-800 text-zinc-400 border border-white/[0.06]"
          }`}
        >
          {decision}
        </span>
      )}
    </div>
  );
}

export function InspectorPanel({
  activeTools,
  trace,
  inspectorTab,
  onTabChange,
  activeUser,
  selectedEmail,
  memories,
  auditLogs,
}: InspectorPanelProps) {
  return (
    <section className="lg:col-span-5 flex flex-col divide-y divide-white/[0.08] h-[calc(100dvh-56px)] bg-[#0b0b0e]">
      {/* Top: Dynamic Tools & Execution Loop */}
      <div className="p-4 flex flex-col max-h-[42%] overflow-hidden">
        <div className="flex items-center justify-between mb-2.5">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-zinc-200">
            <Wrench size={14} className="text-violet-400" />
            <span>Dynamic MCP Tools</span>
          </div>
          <span className="text-[11px] font-mono text-zinc-500 tabular-nums">
            {activeTools.length} loaded
          </span>
        </div>

        <div className="flex flex-wrap gap-1.5 mb-3.5">
          <span className="text-[11px] font-mono px-2 py-0.5 rounded-md bg-white/[0.03] text-zinc-400 border border-white/[0.07]">
            search_tools
          </span>
          {activeTools.map((t) => (
            <span
              key={t}
              className="text-[11px] font-mono px-2 py-0.5 rounded-md bg-violet-500/10 text-violet-300 border border-violet-500/25"
            >
              {t}
            </span>
          ))}
        </div>

        <div className="text-[11px] font-medium text-zinc-500 mb-2">
          Execution Trace
        </div>
        <div className="flex-1 overflow-y-auto space-y-1.5 pr-1">
          {trace.length === 0 ? (
            <p className="text-xs text-zinc-600">Idle. Send a message to inspect graph transitions.</p>
          ) : (
            trace.map((step, i) => <TraceStepRow key={i} step={step} />)
          )}
        </div>
      </div>

      {/* Bottom: CRM, Memory & Audit Inspector */}
      <div className="p-4 flex-1 flex flex-col overflow-hidden">
        <div className="flex items-center gap-1 mb-3">
          <button
            onClick={() => onTabChange("crm")}
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-medium rounded-md transition ${
              inspectorTab === "crm"
                ? "bg-violet-600 text-white"
                : "text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-200"
            }`}
          >
            <Database size={13} />
            CRM State
          </button>
          <button
            onClick={() => onTabChange("memory")}
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-medium rounded-md transition ${
              inspectorTab === "memory"
                ? "bg-violet-600 text-white"
                : "text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-200"
            }`}
          >
            <ClockCounterClockwise size={13} />
            Memory ({memories.length})
          </button>
          <button
            onClick={() => onTabChange("audit")}
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-medium rounded-md transition ${
              inspectorTab === "audit"
                ? "bg-violet-600 text-white"
                : "text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-200"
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
                <div className="rounded-md border border-white/[0.07] bg-white/[0.02] divide-y divide-white/[0.06]">
                  <div className="flex justify-between px-3 py-2">
                    <span className="text-zinc-500">Account</span>
                    <span className="font-mono text-zinc-200">{activeUser.name} ({activeUser.id})</span>
                  </div>
                  <div className="flex justify-between px-3 py-2">
                    <span className="text-zinc-500">Status</span>
                    <span className={`font-mono ${activeUser.status === "active" ? "text-emerald-400" : "text-amber-300"}`}>
                      {activeUser.status}
                    </span>
                  </div>
                  <div className="flex justify-between px-3 py-2">
                    <span className="text-zinc-500">Role &amp; Scopes</span>
                    <span className="font-mono text-zinc-200">
                      {activeUser.role} · {activeUser.permissions.join(", ")}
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
                      <span className="text-zinc-500 mr-2">Lock Reason:</span>
                      {activeUser.lock_reason}
                    </div>
                  )}
                  {activeUser.deletion_hold && (
                    <div className="px-3 py-2 text-amber-300 bg-amber-500/[0.06]">
                      <span className="text-zinc-500 mr-2">Deletion Hold:</span>
                      {activeUser.deletion_hold_reason}
                    </div>
                  )}
                </div>

                {activeUser.otp_logs.length > 0 && (
                  <div className="space-y-1.5">
                    <div className="text-[11px] font-medium text-zinc-500">OTP Delivery Logs</div>
                    <div className="rounded-md border border-white/[0.07] bg-white/[0.02] divide-y divide-white/[0.05]">
                      {activeUser.otp_logs.map((otp, i) => (
                        <div key={i} className="px-3 py-1.5 text-[11px] font-mono text-zinc-300 flex justify-between gap-2">
                          <span>{String(otp.channel)}</span>
                          <span className={otp.status === "delivered" ? "text-emerald-400" : "text-amber-300"}>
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
                    <div className="rounded-md border border-white/[0.07] bg-white/[0.02] divide-y divide-white/[0.05]">
                      {activeUser.sessions.map((s, i) => (
                        <div key={i} className="px-3 py-1.5 text-[11px] font-mono text-zinc-300 flex justify-between gap-2">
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
              <p className="text-zinc-500">Waiting for CRM state from backend...</p>
            ))}

          {inspectorTab === "memory" &&
            (memories.length === 0 ? (
              <p className="text-zinc-500">No cross-session memories recorded for {selectedEmail}.</p>
            ) : (
              memories.map((mem) => (
                <div key={mem.id} className="bg-white/[0.02] p-3 rounded-md border border-white/[0.07] space-y-1">
                  <div className="text-[11px] text-zinc-500 flex justify-between font-mono">
                    <span>{mem.category}</span>
                    <span>{mem.created_at}</span>
                  </div>
                  <p className="text-zinc-200 leading-relaxed">{mem.summary}</p>
                </div>
              ))
            ))}

          {inspectorTab === "audit" &&
            (auditLogs.length === 0 ? (
              <p className="text-zinc-500">No tool audit records yet.</p>
            ) : (
              auditLogs.map((a) => (
                <div key={a.id} className="bg-white/[0.02] p-3 rounded-md border border-white/[0.07] space-y-1">
                  <div className="flex justify-between font-mono text-[11px]">
                    <span className="text-violet-400">{a.tool_name}</span>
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
    </section>
  );
}
