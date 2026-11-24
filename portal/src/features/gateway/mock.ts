/** Dữ liệu minh hoạ cho khung giao diện Gateway AI. Chưa có backend: khi làm thật, thay bằng API /api/gateway/*. */

export type Status = "active" | "paused" | "revoked" | "error";

export const STATUS_META: Record<Status, { label: string; cls: string }> = {
  active: { label: "Hoạt động", cls: "bg-success/10 text-success" },
  paused: { label: "Tạm dừng", cls: "bg-warning/10 text-warning" },
  revoked: { label: "Đã thu hồi", cls: "bg-muted text-muted-foreground" },
  error: { label: "Lỗi", cls: "bg-destructive/10 text-destructive" },
};

export const PROVIDERS = [
  { id: "anthropic", name: "Anthropic", baseUrl: "https://api.anthropic.com", models: ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"], accounts: 2, status: "active" as Status, latency: 820 },
  { id: "openai", name: "OpenAI", baseUrl: "https://api.openai.com/v1", models: ["gpt-5", "gpt-5-mini"], accounts: 1, status: "active" as Status, latency: 690 },
  { id: "gemini", name: "Google Gemini", baseUrl: "https://generativelanguage.googleapis.com", models: ["gemini-2.5-pro", "gemini-2.5-flash"], accounts: 1, status: "paused" as Status, latency: 740 },
  { id: "local", name: "Local (vLLM)", baseUrl: "http://localhost:8001/v1", models: ["qwen3-4b"], accounts: 1, status: "error" as Status, latency: 0 },
];

export const ACCOUNTS = [
  { id: "acc-1", name: "Anthropic - Team chính", provider: "Anthropic", owner: "Phòng CNTT", monthlyLimit: 500, used: 312, status: "active" as Status, keys: 4 },
  { id: "acc-2", name: "Anthropic - Thử nghiệm", provider: "Anthropic", owner: "Phòng DA", monthlyLimit: 100, used: 96, status: "active" as Status, keys: 2 },
  { id: "acc-3", name: "OpenAI - Chung", provider: "OpenAI", owner: "Toàn công ty", monthlyLimit: 300, used: 118, status: "active" as Status, keys: 3 },
  { id: "acc-4", name: "Gemini - Nghiên cứu", provider: "Google Gemini", owner: "Phòng DA", monthlyLimit: 150, used: 12, status: "paused" as Status, keys: 1 },
  { id: "acc-5", name: "Local - Máy chủ nội bộ", provider: "Local (vLLM)", owner: "Phòng CNTT", monthlyLimit: 0, used: 0, status: "error" as Status, keys: 1 },
];

export const KEYS = [
  { id: "k1", name: "Chatbot nội bộ", value: "gw-sk-7f3a••••••••9c21", account: "Anthropic - Team chính", created: "12/10/2026", lastUsed: "2 phút trước", status: "active" as Status },
  { id: "k2", name: "Script OCR", value: "gw-sk-2b90••••••••41de", account: "OpenAI - Chung", created: "03/11/2026", lastUsed: "1 giờ trước", status: "active" as Status },
  { id: "k3", name: "Demo khách hàng", value: "gw-sk-a41c••••••••07fa", account: "Anthropic - Thử nghiệm", created: "20/11/2026", lastUsed: "3 ngày trước", status: "paused" as Status },
  { id: "k4", name: "Key cũ của Huy", value: "gw-sk-91de••••••••b3c8", account: "OpenAI - Chung", created: "05/08/2026", lastUsed: "2 tháng trước", status: "revoked" as Status },
];

export const QUOTAS = [
  { name: "Anthropic - Team chính", used: 312, limit: 500, unit: "USD", resets: "01/12/2026" },
  { name: "Anthropic - Thử nghiệm", used: 96, limit: 100, unit: "USD", resets: "01/12/2026" },
  { name: "OpenAI - Chung", used: 118, limit: 300, unit: "USD", resets: "01/12/2026" },
  { name: "Gemini - Nghiên cứu", used: 12, limit: 150, unit: "USD", resets: "01/12/2026" },
];

export const DAILY = [
  { day: "T2", calls: 1240 }, { day: "T3", calls: 1580 }, { day: "T4", calls: 1410 }, { day: "T5", calls: 1920 },
  { day: "T6", calls: 2210 }, { day: "T7", calls: 640 }, { day: "CN", calls: 410 },
];

export const BY_MODEL = [
  { model: "claude-sonnet-5-5", calls: 5120, tokens: "8,4 triệu", cost: 142.6, p50: 780 },
  { model: "gpt-5-mini", calls: 3380, tokens: "4,1 triệu", cost: 38.2, p50: 540 },
  { model: "claude-haiku-5-5", calls: 2210, tokens: "2,9 triệu", cost: 12.4, p50: 410 },
  { model: "qwen3-4b", calls: 700, tokens: "0,9 triệu", cost: 0, p50: 1900 },
];
