import React, { useState } from "react";
import { api } from "../api.js";
import { useLoad, fmt, short } from "../ui.jsx";

export default function Paths({ isAdmin }) {
  const [data, err, reload] = useLoad(api.paths, [], 8000);
  const [path, setPath] = useState(""); const [rec, setRec] = useState(true); const [msg, setMsg] = useState("");
  const [files, setFiles] = useState(null); const [q, setQ] = useState("");
  const act = async (fn) => { setMsg(""); try { await fn(); await reload(); } catch (e) { setMsg(e.message); } };
  return (
    <>
      <h2>Monitored Files & Folders</h2>
      {isAdmin ? (
        <form className="card row" onSubmit={(e) => { e.preventDefault(); act(async () => { await api.addPath(path, rec); setPath(""); }); }}>
          <input className="grow" placeholder="Absolute path of file or folder, e.g. C:/Projects/Docs or /srv/shared" value={path} onChange={(e) => setPath(e.target.value)} required />
          <label className="inline"><input type="checkbox" checked={rec} onChange={(e) => setRec(e.target.checked)} /> Include subfolders</label>
          <button className="primary">Add & create baseline</button>
        </form>
      ) : <p className="muted">Only an Administrator can add or change monitored locations.</p>}
      {(msg || err) && <div className="error">{msg || err}</div>}
      <div className="card">
        <table><thead><tr><th>Path</th><th>Subfolders</th><th>Baseline files</th><th>State</th><th>Added</th>{isAdmin && <th></th>}</tr></thead>
          <tbody>{(data?.results || []).map((p) => (
            <tr key={p.id}><td className="path">{p.path}</td><td>{p.recursive ? "Yes" : "No"}</td>
              <td>{p.baseline_count} <button className="link" onClick={async () => setFiles({ p, list: (await api.baseline("")).results.filter((f) => f.monitored_path === p.id) })}>view</button></td>
              <td>{p.baseline_requested ? <span className="sev warning">baseline pending</span> : p.active ? <span className="sev info">monitoring</span> : "paused"}</td>
              <td>{fmt(p.created_at)}</td>
              {isAdmin && <td className="actions">
                <button onClick={() => act(() => api.rebuild(p.id))}>Rebuild baseline</button>
                <button onClick={() => act(() => api.updatePath(p.id, { active: !p.active }))}>{p.active ? "Pause" : "Resume"}</button>
                <button className="danger" onClick={() => confirm("Remove this location?") && act(() => api.deletePath(p.id))}>Remove</button></td>}
            </tr>))}</tbody></table>
        {data && data.results.length === 0 && <p className="muted">Nothing monitored yet.</p>}
      </div>
      {files && (
        <div className="card"><h3>Baseline of {files.p.path} <button className="link" onClick={() => setFiles(null)}>close</button></h3>
          <table><thead><tr><th>File</th><th>Size</th><th>SHA-256</th><th>File modified</th></tr></thead>
            <tbody>{files.list.map((f) => <tr key={f.id}><td className="path">{f.file_path}</td><td>{f.size} B</td><td title={f.sha256}><code>{short(f.sha256)}</code></td><td>{f.file_modified_at && fmt(f.file_modified_at)}</td></tr>)}</tbody></table>
        </div>)}
    </>
  );
}
