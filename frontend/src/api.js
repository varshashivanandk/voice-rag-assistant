const BASE = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
const TOKEN_KEY = "rag-admin-token";

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

export const getToken = () => sessionStorage.getItem(TOKEN_KEY) || "";
export const setToken = (token) => sessionStorage.setItem(TOKEN_KEY, token);
export const clearToken = () => sessionStorage.removeItem(TOKEN_KEY);

async function request(path, { method = "GET", json, form, admin = false } = {}) {
  const headers = {};
  if (json) headers["Content-Type"] = "application/json";
  if (admin && getToken()) headers["X-Admin-Token"] = getToken();
  const response = await fetch(`${BASE}${path}`, {
    method,
    headers,
    body: json ? JSON.stringify(json) : form,
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new ApiError(response.status, body.error || "Request failed");
  return body;
}

export const getHealth = () => request("/api/health");
export const getDocuments = () => request("/api/documents");
export const getDomains = () => request("/api/domains");

export function uploadFiles(files, domain) {
  const form = new FormData();
  for (const file of files) form.append("files", file);
  form.append("domain", domain);
  return request("/api/upload", { method: "POST", form, admin: true });
}

export const deleteDocument = (id) => request(`/api/documents/${id}`, { method: "DELETE", admin: true });

export function askQuestion(question, domain, sessionId, clarificationReply = false, inputMode = "text") {
  return request("/api/ask", {
    method: "POST",
    json: { question, domain, session_id: sessionId, clarification_reply: clarificationReply, input_mode: inputMode },
  });
}

export const restoreSession = (sessionId, turns) =>
  request(`/api/session/${sessionId}/restore`, { method: "POST", json: { turns } });
export const clearSession = (sessionId) => request(`/api/session/${sessionId}`, { method: "DELETE" });

export function reportVoiceEvent(event, details = {}) {
  request("/api/analytics/voice-event", { method: "POST", json: { event, ...details } }).catch(() => {});
}

function query(filters = {}) {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([k, v]) => v !== "" && v != null && params.set(k, v));
  const text = params.toString();
  return text ? `?${text}` : "";
}

export const getOverview = (filters) => request(`/api/analytics/overview${query(filters)}`, { admin: true });
export const getQueries = (filters, limit, offset) =>
  request(`/api/analytics/queries${query({ ...filters, limit, offset })}`, { admin: true });
export const recheckGaps = (filters) =>
  request(`/api/analytics/gaps/recheck${query(filters)}`, { method: "POST", admin: true });
export const clearAnalytics = () => request("/api/analytics", { method: "DELETE", admin: true });

export async function downloadExport(filters) {
  const headers = getToken() ? { "X-Admin-Token": getToken() } : {};
  const response = await fetch(`${BASE}/api/analytics/export${query(filters)}`, { headers });
  if (!response.ok) throw new ApiError(response.status, "Export failed");
  const url = URL.createObjectURL(await response.blob());
  const link = Object.assign(document.createElement("a"), { href: url, download: "query_analytics.csv" });
  link.click();
  URL.revokeObjectURL(url);
}
