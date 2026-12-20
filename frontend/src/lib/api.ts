import { authFetch } from "@/lib/auth";
import { cachedGet, invalidateApiCache as invalidateCache } from "@/lib/api-cache";
import type { CacheOptions } from "@/lib/api-cache";

export { invalidateApiCache } from "@/lib/api-cache";
export type { CacheOptions };

const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").trim().replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export interface InterruptPayload {
  type: string;
  tool_name: string;
  args: Record<string, unknown>;
  risk_tier: string;
  risk_reason: string;
}

export interface ChatMessage {
  role: string;
  content: string;
  id?: string;
  name?: string;
  tool_calls?: Array<{ id: string; name: string; args: Record<string, unknown> }>;
}

export interface ChatResponse {
  thread_id: string;
  status: "completed" | "interrupted";
  reply: string;
  interrupt_payload: InterruptPayload | null;
  active_tools: string[];
  trace: Array<Record<string, unknown>>;
  messages: ChatMessage[];
  suggestions?: string[];
  conversation_closed?: boolean;
  ticket_status?: string;
  troy_paused?: boolean;
  streaming_reply?: string;
  streaming_message_id?: string;
  streaming_status?: string;
  streaming_active?: boolean;
  review_state?: { status: "running" | "completed" | "rejected" | "failed"; label: string } | null;
  pending_customer_action?: { type: string; label: string; description?: string } | null;
}

export interface CrmUser {
  id: string;
  email: string;
  name: string;
  status: string;
  lock_reason: string | null;
  role: string;
  permissions: string[];
  mfa_enabled: boolean;
  mfa_status: string;
  phone: string | null;
  deletion_hold: boolean;
  deletion_hold_reason: string | null;
  login_attempts: Array<Record<string, unknown>>;
  otp_logs: Array<Record<string, unknown>>;
  sessions: Array<Record<string, unknown>>;
}

export interface MemoryItem {
  id: number;
  user_key: string;
  category: string;
  summary: string;
  thread_id: string | null;
  created_at: string;
}

export interface AuditItem {
  id: number;
  thread_id: string;
  user_key: string | null;
  tool_name: string;
  args_json: string;
  risk_tier: string;
  approval_status: string;
  operator_note: string | null;
  result_json: string | null;
  created_at: string;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await authFetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options?.headers || {}),
    },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new ApiError(res.status, `API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

function getCached<T>(path: string, ttlMs = 0, options?: CacheOptions): Promise<T> {
  return cachedGet<T>(path, ttlMs, () => request<T>(path), options);
}

const REFERENCE_DATA_TTL_MS = 30_000;
const INSPECTOR_DATA_TTL_MS = 10_000;

export function sendChat(threadId: string, message: string, userEmail: string): Promise<ChatResponse> {
  return request<ChatResponse>("/api/chat", {
    method: "POST",
    body: JSON.stringify({ thread_id: threadId, message, user_email: userEmail }),
  });
}

export interface StreamHandlers {
  onSnapshot?: (response: ChatResponse) => void;
  onStatus?: (message: string) => void;
  onToken?: (token: string, messageId?: string) => void;
  onDone?: (response: ChatResponse) => void;
  onError?: (detail: string) => void;
  /** Called on response headers and on every received chunk, including SSE heartbeats. */
  onActivity?: () => void;
}

async function consumeSse(res: Response, handlers: StreamHandlers): Promise<void> {
  if (!res.ok || !res.body) {
    const text = await res.text();
    throw new ApiError(res.status, `API ${res.status}: ${text}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    if (value) handlers.onActivity?.();
    buffer += decoder.decode(value, { stream: true });

    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";

    for (const frame of frames) {
      let eventName = "message";
      const dataLines: string[] = [];
      for (const line of frame.split("\n")) {
        if (line.startsWith("event:")) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          dataLines.push(line.slice(5).trim());
        }
      }
      if (dataLines.length === 0) continue;
      const payload = JSON.parse(dataLines.join("\n"));
      if (eventName === "snapshot") {
        handlers.onSnapshot?.(payload as ChatResponse);
      } else if (eventName === "status") {
        handlers.onStatus?.(payload.message ?? "");
      } else if (eventName === "token") {
        handlers.onToken?.(payload.token ?? "", payload.message_id);
      } else if (eventName === "done") {
        handlers.onDone?.(payload as ChatResponse);
      } else if (eventName === "error") {
        handlers.onError?.(payload.detail ?? "Stream error");
      }
    }
  }
}

export async function streamChat(
  threadId: string,
  message: string,
  userEmail: string,
  handlers: StreamHandlers,
  signal?: AbortSignal
): Promise<void> {
  const res = await authFetch(`${API_BASE}/api/chat/stream`, {
    method: "POST",
    signal,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ thread_id: threadId, message, user_email: userEmail }),
  });
  return consumeSse(res, handlers);
}

export async function streamApproval(
  threadId: string,
  approved: boolean,
  note: string,
  handlers: StreamHandlers
): Promise<void> {
  const res = await authFetch(`${API_BASE}/api/approvals/${encodeURIComponent(threadId)}/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ approved, note }),
  });
  return consumeSse(res, handlers);
}

export function resolveApproval(threadId: string, approved: boolean, note: string): Promise<ChatResponse> {
  return request<ChatResponse>(`/api/approvals/${encodeURIComponent(threadId)}`, {
    method: "POST",
    body: JSON.stringify({ approved, note }),
  });
}

export function fetchCrmUsers(options?: CacheOptions): Promise<{ users: CrmUser[] }> {
  return getCached<{ users: CrmUser[] }>("/api/crm/users", REFERENCE_DATA_TTL_MS, options);
}

export function fetchUserMemory(
  userKey: string,
  options?: CacheOptions
): Promise<{ memories: MemoryItem[]; audit_logs: AuditItem[] }> {
  return getCached<{ memories: MemoryItem[]; audit_logs: AuditItem[] }>(
    `/api/memory/${encodeURIComponent(userKey)}`,
    INSPECTOR_DATA_TTL_MS,
    options
  );
}

export function fetchAuditLogs(options?: CacheOptions): Promise<{ audit_logs: AuditItem[] }> {
  return getCached<{ audit_logs: AuditItem[] }>("/api/audit", INSPECTOR_DATA_TTL_MS, options);
}

export function fetchHealth(options?: CacheOptions): Promise<{ status: string; agent: string; model: string }> {
  return getCached<{ status: string; agent: string; model: string }>("/health", REFERENCE_DATA_TTL_MS, options);
}

export async function resetAndSeed(): Promise<{ status: string; users_seeded: number }> {
  const result = await request<{ status: string; users_seeded: number }>("/api/admin/reset-seed", {
    method: "POST",
  });
  invalidateCache();
  return result;
}

export interface SupportTicket {
  thread_id: string;
  user_email: string;
  customer_name: string;
  category: string;
  last_message: string;
  status: "active" | "troy_thinking" | "awaiting_approval" | "resolved" | "closed";
  pending_tool: string | null;
  pending_args: Record<string, unknown> | null;
  pending_risk_reason: string | null;
  is_typing: boolean;
  message_count?: number;
  troy_paused?: boolean;
  created_at?: string;
  updated_at: string;
}

export function fetchTickets(options?: CacheOptions): Promise<{ tickets: SupportTicket[]; pending_approvals: number }> {
  return getCached<{ tickets: SupportTicket[]; pending_approvals: number }>("/api/tickets", 0, options);
}

export function fetchThread(threadId: string, options?: CacheOptions): Promise<ChatResponse> {
  return getCached<ChatResponse>(`/api/threads/${encodeURIComponent(threadId)}`, 0, options);
}

export function sendTypingStatus(
  threadId: string,
  userEmail: string,
  isTyping: boolean,
  options?: { keepalive?: boolean }
): Promise<{ ok: boolean }> {
  return request<{ ok: boolean }>("/api/tickets/typing", {
    method: "POST",
    keepalive: options?.keepalive,
    body: JSON.stringify({ thread_id: threadId, user_email: userEmail, is_typing: isTyping }),
  });
}

export function sendSupportReply(
  threadId: string,
  message: string,
  operatorName = "Support Agent"
): Promise<ChatResponse> {
  return request<ChatResponse>(`/api/tickets/${encodeURIComponent(threadId)}/reply`, {
    method: "POST",
    body: JSON.stringify({ message, operator_name: operatorName }),
  });
}

export function deleteTicket(threadId: string): Promise<{ deleted: boolean }> {
  return request(`/api/tickets/${encodeURIComponent(threadId)}`, { method: "DELETE" });
}

export function clearTickets(): Promise<{ cleared: number }> {
  return request<{ cleared: number }>("/api/tickets/clear", {
    method: "POST",
  });
}

export type CrmDomainRecords = Record<string, Array<Record<string, unknown>>>;

export function fetchCrmRecords(options?: CacheOptions): Promise<CrmDomainRecords> {
  return getCached<CrmDomainRecords>("/api/crm/records", REFERENCE_DATA_TTL_MS, options);
}

export function reportAgentMessage(threadId: string, messageIndex: number, reason: string, content: string): Promise<{ id: number; reported: boolean }> {
  return request(`/api/threads/${encodeURIComponent(threadId)}/reports`, {
    method: "POST", body: JSON.stringify({ message_index: messageIndex, reason, message_content: content }),
  });
}

export async function observeThread(threadId: string, handlers: StreamHandlers, signal: AbortSignal): Promise<void> {
  const response = await authFetch(`${API_BASE}/api/threads/${encodeURIComponent(threadId)}/events`, { signal });
  if (response.ok) handlers.onActivity?.();
  return consumeSse(response, handlers);
}

export function closeTicket(threadId: string): Promise<{ closed: boolean; thread_id: string }> {
  return request(`/api/tickets/${encodeURIComponent(threadId)}/close`, { method: "POST" });
}

export function triggerCustomerEvent(threadId: string, eventType = "password_reset_completed"): Promise<ChatResponse> {
  return request<ChatResponse>(`/api/threads/${encodeURIComponent(threadId)}/customer-event`, {
    method: "POST",
    body: JSON.stringify({ event_type: eventType }),
  });
}

export function setTroyPaused(threadId: string, paused: boolean): Promise<{ thread_id: string; troy_paused: boolean }> {
  return request(`/api/tickets/${encodeURIComponent(threadId)}/troy-mode`, {
    method: "POST",
    body: JSON.stringify({ paused }),
  });
}
