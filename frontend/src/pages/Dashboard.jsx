import React from "react";
import { api } from "../api.js";
import { useLoad, EventTable, fmt } from "../ui.jsx";

export default function Dashboard({ go }) {
  const [d, err] = useLoad(api.dashboard, [], 5000);
  if (err) return <div className="error">{err}</div>;
  if (!d) return <p>Loading…</p>;
  const max = Math.max(1, ...d.events_per_day.map((x) => x.count));
  return (
    <>
      <h2>Dashboard</h2>
      <div className="stats">
        <div className="card stat"><b>{d.monitored_paths}</b><span>Monitored locations</span></div>
        <div className="card stat"><b>{d.baseline_files}</b><span>Baseline files</span></div>
        <div className="card stat"><b>{d.events_7d}</b><span>Events (7 days)</span></div>
        <div className="card stat warn"><b>{d.violations_7d}</b><span>Violations (7 days)</span></div>
        <div className="card stat danger clickable" onClick={() => go("alerts")}><b>{d.open_alerts}</b><span>Open alerts</span></div>
      </div>
      <div className="grid2">
        <div className="card"><h3>Events per day</h3>
          {d.events_per_day.length === 0 ? <p className="muted">No activity yet.</p> :
            <div className="bars">{d.events_per_day.map((x) => (
              <div key={x.date} className="bar" title={`${x.date}: ${x.count}`}><span className="v">{x.count}</span><div style={{ height: (x.count / max) * 100 + "%" }} /><small>{x.date.slice(5)}</small></div>))}</div>}
        </div>
        <div className="card"><h3>Open alerts</h3>
          {d.recent_alerts.length === 0 ? <p className="muted">No open alerts.</p> :
            <ul className="alertlist">{d.recent_alerts.map((a) => <li key={a.id}><span className={"sev " + a.severity}>{a.severity}</span> {a.message}<div className="muted">{fmt(a.created_at)}</div></li>)}</ul>}
        </div>
      </div>
      <div className="card"><h3>Recent activity</h3><EventTable events={d.recent_events} /></div>
    </>
  );
}
