const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000/api";
export const session = {
  get: () => { try { return JSON.parse(localStorage.getItem("fim_session")); } catch { return null; } },
  set: (s) => localStorage.setItem("fim_session", JSON.stringify(s)),
  clear: () => localStorage.removeItem("fim_session"),
};
async function request(path, opts = {}) {
  const s = session.get();
  const res = await fetch(BASE + path, {
    ...opts,
    headers: { "Content-Type": "application/json", ...(s ? { Authorization: "Token " + s.token } : {}), ...(opts.headers || {}) },
  });
  if (res.status === 401) { session.clear(); window.location.reload(); }
  if (!res.ok) {
    let msg = res.statusText;
    try { const j = await res.json(); msg = j.detail || Object.values(j).flat().join(" ") || msg; } catch {}
    throw new Error(msg);
  }
  return res.status === 204 ? null : res.json();
}
export const api = {
  login: (username, password) => request("/auth/login/", { method: "POST", body: JSON.stringify({ username, password }) }),
  register: (b) => request("/auth/register/", { method: "POST", body: JSON.stringify(b) }),
  requestReset: (email) => request("/auth/password-reset/", { method: "POST", body: JSON.stringify({ email }) }),
  confirmReset: (b) => request("/auth/password-reset/confirm/", { method: "POST", body: JSON.stringify(b) }),
  logout: () => request("/auth/logout/", { method: "POST" }),
  dashboard: () => request("/dashboard/"),
  paths: () => request("/paths/?page_size=100"),
  addPath: (path, recursive) => request("/paths/", { method: "POST", body: JSON.stringify({ path, recursive }) }),
  updatePath: (id, body) => request(`/paths/${id}/`, { method: "PATCH", body: JSON.stringify(body) }),
  deletePath: (id) => request(`/paths/${id}/`, { method: "DELETE" }),
  rebuild: (id) => request(`/paths/${id}/rebuild_baseline/`, { method: "POST" }),
  baseline: (q = "") => request(`/baseline/?q=${encodeURIComponent(q)}`),
  events: (params) => request("/events/?" + new URLSearchParams(params)),
  alerts: (params) => request("/alerts/?" + new URLSearchParams(params)),
  ack: (id) => request(`/alerts/${id}/acknowledge/`, { method: "POST" }),
  report: (params) => request("/reports/?" + new URLSearchParams(params)),
  async downloadCsv(params) {
    const s = session.get();
    const res = await fetch(BASE + "/reports/?" + new URLSearchParams({ ...params, export: "csv" }), { headers: { Authorization: "Token " + s.token } });
    const blob = await res.blob(); const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = "integrity_report.csv"; a.click();
  },
};
