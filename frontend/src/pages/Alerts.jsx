import React, { useState } from "react";
import { api } from "../api.js";
import { useLoad, fmt } from "../ui.jsx";

export default function Alerts({ isAdmin }) {
  const [open, setOpen] = useState(true);
  const [data, err, reload] = useLoad(() => api.alerts(open ? { acknowledged: "0" } : {}), [open], 5000);
  return (
    <>
      <h2>Alerts</h2>
      <div className="card row">
        <label className="inline"><input type="checkbox" checked={open} onChange={(e) => setOpen(e.target.checked)} /> Show only unacknowledged</label>
        {!isAdmin && <span className="muted">Only an Administrator can acknowledge alerts.</span>}
      </div>
      {err && <div className="error">{err}</div>}
      <div className="card">
        {data && data.results.length === 0 && <p className="muted">No alerts.</p>}
        <ul className="alertlist big">{(data?.results || []).map((a) => (
          <li key={a.id} className={a.acknowledged ? "ack" : ""}>
            <span className={"sev " + a.severity}>{a.severity}</span> <b>{a.message}</b>
            <div className="muted">{fmt(a.created_at)} · {a.event.file_path}</div>
            {isAdmin && !a.acknowledged && <button onClick={async () => { await api.ack(a.id); reload(); }}>Acknowledge</button>}
            {a.acknowledged && <span className="muted"> acknowledged</span>}
          </li>))}</ul>
      </div>
    </>
  );
}
