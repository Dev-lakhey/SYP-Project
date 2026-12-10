import React, { useState } from "react";
import { api } from "../api.js";
import { EventTable } from "../ui.jsx";

const iso = (d) => d.toISOString().slice(0, 10);
export default function Reports() {
  const [range, setRange] = useState({ from: iso(new Date(Date.now() - 7 * 864e5)), to: iso(new Date()) });
  const [rep, setRep] = useState(null); const [err, setErr] = useState("");
  const run = async () => { setErr(""); try { setRep(await api.report(range)); } catch (e) { setErr(e.message); } };
  return (
    <>
      <h2>Reports</h2>
      <div className="card row">
        <label className="inline">From <input type="date" value={range.from} onChange={(e) => setRange({ ...range, from: e.target.value })} /></label>
        <label className="inline">To <input type="date" value={range.to} onChange={(e) => setRange({ ...range, to: e.target.value })} /></label>
        <button className="primary" onClick={run}>Generate report</button>
        <button onClick={() => api.downloadCsv(range)}>Download CSV</button>
        <button onClick={() => window.print()}>Print</button>
      </div>
      {err && <div className="error">{err}</div>}
      {rep && (
        <div className="card">
          <h3>File integrity report: {range.from} to {range.to}</h3>
          <div className="stats">
            <div className="stat"><b>{rep.total}</b><span>Total events</span></div>
            <div className="stat"><b>{rep.violations}</b><span>Violations</span></div>
            {Object.entries(rep.by_type).map(([k, v]) => <div className="stat" key={k}><b>{v}</b><span>{k}</span></div>)}
          </div>
          {rep.top_files.length > 0 && <><h4>Most active files</h4><ul>{rep.top_files.map((t) => <li key={t.file_path}>{t.file_path} <span className="muted">({t.n})</span></li>)}</ul></>}
          <h4>Events</h4><EventTable events={rep.events} />
        </div>)}
    </>
  );
}
