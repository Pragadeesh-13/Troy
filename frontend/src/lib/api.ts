const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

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
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options?.headers || {}),
    },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export function sendChat(threadId: string, message: string, userEmail: string): Promise<ChatResponse> {
  return request<ChatResponse>("/api/chat", {
    method: "POST",
    body: JSON.stringify({ thread_id: threadId, message, user_email: userEmail }),
  });
}

export function resolveApproval(threadId: string, approved: boolean, note: string): Promise<ChatResponse> {
  return request<ChatResponse>(`/api/approvals/${encodeURIComponent(threadId)}`, {
    method: "POST",
    body: JSON.stringify({ approved, note }),
  });
}

export function fetchCrmUsers(): Promise<{ users: CrmUser[] }> {
  return request<{ users: CrmUser[] }>("/api/crm/users");
}

export function fetchUserMemory(userKey: string): Promise<{ memories: MemoryItem[]; audit_logs: AuditItem[] }> {
  return request<{ memories: MemoryItem[]; audit_logs: AuditItem[] }>(
    `/api/memory/${encodeURIComponent(userKey)}`
  );
}

export function fetchAuditLogs(): Promise<{ audit_logs: AuditItem[] }> {
  return request<{ audit_logs: AuditItem[] }>("/api/audit");
}

export function fetchHealth(): Promise<{ status: string; agent: string; model: string }> {
  return request<{ status: string; agent: string; model: string }>("/health");
}

export function resetAndSeed(): Promise<{ status: string; users_seeded: number }> {
  return request<{ status: string; users_seeded: number }>("/api/admin/reset-seed", {
    method: "POST",
  });
}
