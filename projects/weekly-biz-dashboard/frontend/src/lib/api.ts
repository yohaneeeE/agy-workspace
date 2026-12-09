export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface IntegrationStatus {
  gemini_configured: boolean;
  imap_configured: boolean;
  sheets_configured: boolean;
  weekly_scheduler: boolean;
  schedule: string;
}

export interface KpiCardData {
  metric_name: string;
  category: string;
  value: number;
  unit: string;
  previous_value: number | null;
  change_pct: number | null;
}

export interface AnomalyData {
  metric_name: string;
  current: number;
  previous: number | null;
  change_pct: number;
  unit: string;
  direction: "up" | "down";
}

export interface WeeklyAnalysis {
  id: number;
  week_start: string;
  summary: string;
  highlights: string[];
  anomalies: string[];
  recommendations: string[];
  generated_by: string;
  created_at: string;
}

export interface IngestionLog {
  id: number;
  source_type: string;
  message_id: string;
  sender: string;
  subject: string;
  received_at: string;
  week_start: string;
  status: string;
  records_count: number;
  synced_to_sheets: number;
}

export interface DashboardResponse {
  active_week: string | null;
  previous_week: string | null;
  weeks: string[];
  total_records: number;
  unsynced_records: number;
  kpi_cards: KpiCardData[];
  trend_metrics: string[];
  trend_series: Array<Record<string, string | number>>;
  category_breakdown: Array<{ category: string; count: number }>;
  anomalies: AnomalyData[];
  analysis: WeeklyAnalysis | null;
  recent_ingestions: IngestionLog[];
}

export interface MetricRecord {
  id: number;
  ingestion_id: number;
  week_start: string;
  metric_name: string;
  category: string;
  value_num: number | null;
  value_text: string;
  unit: string;
  notes: string;
  synced_to_sheets: number;
  source_type: string;
  sender: string;
  subject: string;
}

export interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

async function apiFetch<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    cache: "no-store",
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody.detail || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export function fetchHealth(): Promise<{ status: string; integrations: IntegrationStatus }> {
  return apiFetch("/api/health");
}

export function fetchDashboard(week?: string): Promise<DashboardResponse> {
  const q = week ? `?week=${encodeURIComponent(week)}` : "";
  return apiFetch(`/api/dashboard${q}`);
}

export function fetchRecords(params: {
  week?: string;
  category?: string;
  q?: string;
}): Promise<{ records: MetricRecord[]; count: number }> {
  const sp = new URLSearchParams();
  if (params.week) sp.set("week", params.week);
  if (params.category) sp.set("category", params.category);
  if (params.q) sp.set("q", params.q);
  const qs = sp.toString();
  return apiFetch(`/api/records${qs ? `?${qs}` : ""}`);
}

export function loadSampleData(): Promise<{
  status: string;
  loaded_files: number;
  records_count: number;
}> {
  return apiFetch("/api/sync/sample", { method: "POST" });
}

export function syncImapInbox(): Promise<{
  status: string;
  message: string;
  ingested_emails: number;
  ingested_records: number;
}> {
  return apiFetch("/api/sync/imap", { method: "POST" });
}

export function syncGoogleSheets(): Promise<{
  status: string;
  message: string;
  synced_count: number;
}> {
  return apiFetch("/api/sheets/sync", { method: "POST" });
}

export function ingestEmailText(payload: {
  subject: string;
  sender: string;
  week_start?: string;
  body: string;
}): Promise<{ status: string; message?: string; records_count: number }> {
  return apiFetch("/api/sync/text", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function uploadReportFile(
  file: File,
  weekStart?: string,
  subject?: string
): Promise<{ status: string; message?: string; records_count: number }> {
  const form = new FormData();
  form.append("file", file);
  if (weekStart) form.append("week_start", weekStart);
  if (subject) form.append("subject", subject);
  return apiFetch("/api/sync/upload", { method: "POST", body: form });
}

export function regenerateAnalysis(week_start?: string): Promise<{ analysis: WeeklyAnalysis | null }> {
  return apiFetch("/api/analysis/generate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ week_start: week_start || null }),
  });
}

export function fetchChatHistory(): Promise<{ messages: ChatMessage[] }> {
  return apiFetch("/api/chat");
}

export function sendChatQuestion(question: string, week_start?: string): Promise<{
  reply: ChatMessage;
  messages: ChatMessage[];
}> {
  return apiFetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, week_start: week_start || null }),
  });
}
