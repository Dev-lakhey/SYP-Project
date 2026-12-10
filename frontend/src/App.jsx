import React, { useState } from "react";
import { api, session } from "./api.js";
import Dashboard from "./pages/Dashboard.jsx";
import Paths from "./pages/Paths.jsx";
import Events from "./pages/Events.jsx";
import Alerts from "./pages/Alerts.jsx";
import Reports from "./pages/Reports.jsx";

const Mark = () => <span className="mark" aria-hidden="true"><i /><i /><i /><i /></span>;

function Shell({ title, sub, children }) {
  return (
    <div className="auth-page">
      <div className="auth-box">
        <div className="auth-top">
          <div className="brand"><Mark />File Logger</div>
          <p>file integrity monitor</p>
        </div>
        <div className="bands" aria-hidden="true"><i /><i /><i /></div>
        <div className="auth"><h1>{title}</h1><p className="muted">{sub}</p>{children}</div>
      </div>
    </div>
  );
}

function Login({ onLogin, go, notice }) {
  const [u, setU] = useState(""); const [p, setP] = useState(""); const [err, setErr] = useState("");
  const submit = async (e) => {
    e.preventDefault(); setErr("");
    try { const s = await api.login(u, p); session.set(s); onLogin(s); } catch (x) { setErr(x.message); }
  };
  return (
    <Shell title="Sign in" sub="Use your File Logger account.">
      <form className="login" onSubmit={submit}>
        {notice && <div className="notice">{notice}</div>}
        <label>Username<input value={u} onChange={(e) => setU(e.target.value)} autoFocus autoComplete="username" /></label>
        <label>Password<input type="password" value={p} onChange={(e) => setP(e.target.value)} autoComplete="current-password" /></label>
        {err && <div className="error">{err}</div>}
        <button className="primary">Sign in</button>
      </form>
      <div className="row between"><button className="link" onClick={() => go("forgot")}>Forgot password?</button>
        <button className="link" onClick={() => go("register")}>Create account</button></div>
    </Shell>
  );
}

function Register({ onLogin, go }) {
  const [f, setF] = useState({ username: "", email: "", password: "", password_confirm: "" });
  const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const submit = async (e) => {
    e.preventDefault(); setErr("");
    if (f.password !== f.password_confirm) return setErr("Passwords do not match.");
    setBusy(true);
    try { const s = await api.register(f); session.set(s); onLogin(s); } catch (x) { setErr(x.message); setBusy(false); }
  };
  return (
    <Shell title="Create account" sub="Basic access: view the dashboard, activity log, alerts and reports.">
      <form className="login" onSubmit={submit}>
        <label>Username<input value={f.username} onChange={set("username")} autoFocus autoComplete="username" /></label>
        <label>E-mail<input type="email" value={f.email} onChange={set("email")} autoComplete="email" /></label>
        <label>Password<input type="password" value={f.password} onChange={set("password")} autoComplete="new-password" /></label>
        <label>Confirm password<input type="password" value={f.password_confirm} onChange={set("password_confirm")} autoComplete="new-password" /></label>
        <p className="muted">At least 8 characters; not a common or all-numeric password. Your e-mail is used for password recovery.</p>
        {err && <div className="error">{err}</div>}
        <button className="primary" disabled={busy}>Create account</button>
      </form>
      <button className="link" onClick={() => go("login")}>Back to sign in</button>
    </Shell>
  );
}

function Forgot({ go }) {
  const [email, setEmail] = useState(""); const [err, setErr] = useState(""); const [done, setDone] = useState("");
  const submit = async (e) => {
    e.preventDefault(); setErr("");
    try { const r = await api.requestReset(email); setDone(r.detail); } catch (x) { setErr(x.message); }
  };
  return (
    <Shell title="Reset password" sub="Enter the e-mail address on your account and we will send you a reset link.">
      {done ? <div className="notice">{done} Check your inbox (and spam folder); the link expires in 1 hour.</div> : (
        <form className="login" onSubmit={submit}>
          <label>E-mail<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoFocus autoComplete="email" /></label>
          {err && <div className="error">{err}</div>}
          <button className="primary">Send reset link</button>
        </form>)}
      <button className="link" onClick={() => go("login")}>Back to sign in</button>
    </Shell>
  );
}

function ResetPassword({ uid, token, go, onDone }) {
  const [f, setF] = useState({ password: "", password_confirm: "" }); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault(); setErr("");
    if (f.password !== f.password_confirm) return setErr("Passwords do not match.");
    setBusy(true);
    try { await api.confirmReset({ uid, token, ...f }); onDone("Password changed. Sign in with your new password."); } catch (x) { setErr(x.message); setBusy(false); }
  };
  return (
    <Shell title="Choose a new password" sub="Pick a password you have not used elsewhere.">
      <form className="login" onSubmit={submit}>
        <label>New password<input type="password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} autoFocus autoComplete="new-password" /></label>
        <label>Confirm new password<input type="password" value={f.password_confirm} onChange={(e) => setF({ ...f, password_confirm: e.target.value })} autoComplete="new-password" /></label>
        {err && <div className="error">{err}</div>}
        <button className="primary" disabled={busy}>Change password</button>
      </form>
      <button className="link" onClick={() => go("forgot")}>Request a new link</button>
    </Shell>
  );
}

function readResetLink() {
  const q = new URLSearchParams(window.location.search);
  if (!q.get("reset_uid") || !q.get("reset_token")) return null;
  const link = { uid: q.get("reset_uid"), token: q.get("reset_token") };
  window.history.replaceState({}, "", window.location.pathname);  // keep the token out of the address bar/history
  return link;
}

function Auth({ onLogin }) {
  const [reset] = useState(readResetLink);
  const [view, setView] = useState(reset ? "reset" : "login");
  const [notice, setNotice] = useState("");
  const go = (v) => { setNotice(""); setView(v); };
  if (view === "register") return <Register onLogin={onLogin} go={go} />;
  if (view === "forgot") return <Forgot go={go} />;
  if (view === "reset") return <ResetPassword {...reset} go={go} onDone={(m) => { setNotice(m); setView("login"); }} />;
  return <Login onLogin={onLogin} go={go} notice={notice} />;
}

const TABS = [["dashboard", "Dashboard"], ["paths", "Monitored Files"], ["events", "Activity Log"], ["alerts", "Alerts"], ["reports", "Reports"]];

export default function App() {
  const [s, setS] = useState(session.get());
  const [tab, setTab] = useState("dashboard");
  if (!s) return <Auth onLogin={setS} />;
  const isAdmin = s.role === "admin";
  const logout = async () => { try { await api.logout(); } catch {} session.clear(); setS(null); };
  return (
    <div className="app">
      <header>
        <div className="brand"><Mark />File Logger</div>
        <nav>{TABS.map(([k, l]) => <button key={k} className={tab === k ? "active" : ""} onClick={() => setTab(k)}>{l}</button>)}</nav>
        <div className="who"><span className={"role " + s.role}>{isAdmin ? "Administrator" : "Monitoring User"}</span> <span className="uname">{s.username}</span>
          <button onClick={logout}>Sign out</button></div>
      </header>
      <main>
        {tab === "dashboard" && <Dashboard go={setTab} />}
        {tab === "paths" && <Paths isAdmin={isAdmin} />}
        {tab === "events" && <Events />}
        {tab === "alerts" && <Alerts isAdmin={isAdmin} />}
        {tab === "reports" && <Reports />}
      </main>
    </div>
  );
}
