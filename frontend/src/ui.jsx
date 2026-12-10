import React, { useEffect, useState } from "react";
export const short = (h) => (h ? h.slice(0, 10) + "…" : "—");
export const fmt = (t) => new Date(t).toLocaleString();
export const Badge = ({ type }) => <span className={"badge " + type}>{type}</span>;
export function useLoad(fn, deps = [], every = 0) {
  const [data, setData] = useState(null); const [error, setError] = useState("");
  useEffect(() => {
    let alive = true;
    const run = () => fn().then((d) => alive && (setData(d), setError(""))).catch((e) => alive && setError(e.message));
    run(); const t = every ? setInterval(run, every) : null;
    return () => { alive = false; t && clearInterval(t); };
  }, deps);
  return [data, error, () => fn().then(setData)];
}
export function EventTable({ events }) {
  if (!events.length) return <p className="muted">No events.</p>;
  return (
    <table>
      <thead><tr><th>Time</th><th>Event</th><th>File</th><th>Baseline hash</th><th>New hash</th><th>Status</th></tr></thead>
      <tbody>{events.map((e) => (
        <tr key={e.id} className={e.is_violation ? "violation" : ""}>
          <td>{fmt(e.occurred_at)}</td><td><Badge type={e.event_type} /></td>
          <td className="path" title={e.file_path}>{e.file_path}{e.old_path && <div className="muted">from {e.old_path}</div>}</td>
          <td title={e.baseline_hash}><code>{short(e.baseline_hash)}</code></td>
          <td title={e.new_hash}><code>{short(e.new_hash)}</code></td>
          <td>{e.is_violation ? <span className={"sev " + (e.alert?.severity || "warning")}>{e.alert?.severity || "violation"}</span> : <span className="muted">ok</span>}</td>
        </tr>))}</tbody>
    </table>
  );
}
