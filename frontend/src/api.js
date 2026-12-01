const configured = (import.meta.env.VITE_API_URL || "").trim();
const localHost = ["localhost", "127.0.0.1"].includes(window.location.hostname);
const BASE = (configured || (localHost ? "http://localhost:8000" : "")).replace(/\/$/, "");

async function request(path, options = {}) {
  const response = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const text = await response.text();
  const data = text ? JSON.parse(text) : null;
  if (!response.ok) {
    const detail = data && data.detail ? data.detail : `Request failed (${response.status})`;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return data;
}

export const api = {
  base: BASE,
  health: () => request("/health"),
  shop: () => request("/shop"),
  customers: () => request("/customers"),
  addCustomer: (body) => request("/customers", { method: "POST", body: JSON.stringify(body) }),
  balance: (id) => request(`/customers/${id}/balance`),
  history: (id) => request(`/customers/${id}/entries`),
  parse: (body) => request("/parse", { method: "POST", body: JSON.stringify(body) }),
  createEntry: (body) => request("/entries", { method: "POST", body: JSON.stringify(body) }),
  undo: (id) => request(`/entries/${id}/undo`, { method: "POST" }),
  summary: () => request("/summary/today"),
  reminder: (body) => request("/reminders/draft", { method: "POST", body: JSON.stringify(body) }),
  autoReminders: () => request("/reminders/auto"),
  runAutoReminders: (confirm = true) => request(`/reminders/auto/run?confirm=${confirm}`, { method: "POST" }),
  reminderLogs: () => request("/reminders/logs"),
  ageDemoBalance: () => request("/reminders/demo/age?confirm=true&days=35", { method: "POST" }),
  setConsent: (id, whatsappOptIn) =>
    request(`/customers/${id}/consent`, { method: "POST", body: JSON.stringify({ whatsapp_opt_in: whatsappOptIn }) }),
  deleteAll: () => request("/shop/data?confirm=true", { method: "DELETE" }),
};
