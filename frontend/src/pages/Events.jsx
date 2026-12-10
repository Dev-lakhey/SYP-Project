import React, { useState } from "react";
import { api } from "../api.js";
import { useLoad, EventTable } from "../ui.jsx";

export default function Events() {
  const [f, setF] = useState({ q: "", event_type: "", violation: "", from: "", to: "" });
  const [page, setPage] = useState(1);
  const params = Object.fromEntries(Object.entries({ ...f, page }).filter(([, v]) => v));
  const [data, err] = useLoad(() => api.events(params), [JSON.stringify(params)], 5000);
  const set = (k) => (e) => { setPage(1); setF({ ...f, [k]: e.target.value }); };
  return (
    <>
      <h2>Activity Log</h2>
      <div className="card row">
        <input className="grow" placeholder="Search file path…" value={f.q} onChange={set("q")} />
        <select value={f.event_type} onChange={set("event_type")}><option value="">All events</option>
          {["created", "modified", "deleted", "renamed"].map((t) => <option key={t}>{t}</option>)}</select>
        <select value={f.violation} onChange={set("violation")}><option value="">All</option><option value="1">Violations only</option></select>
        <label className="inline">From <input type="date" value={f.from} onChange={set("from")} /></label>
        <label className="inline">To <input type="date" value={f.to} onChange={set("to")} /></label>
      </div>
      {err && <div className="error">{err}</div>}
      <div className="card">{data ? <EventTable events={data.results} /> : <p>Loading…</p>}
        {data && <div className="pager"><button disabled={!data.previous} onClick={() => setPage(page - 1)}>Prev</button>
          <span>Page {page} · {data.count} events</span><button disabled={!data.next} onClick={() => setPage(page + 1)}>Next</button></div>}
      </div>
    </>
  );
}
