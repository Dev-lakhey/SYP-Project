"""File Logger monitoring service.

Watchdog -> monitoring logic (debounce, hash, filter) -> Django REST API.
Config comes from the API (paths chosen by the administrator), so no local config is needed
beyond the server URL and the shared monitor key.

Usage:  python monitor.py --api http://localhost:8000/api --key dev-monitor-key
"""
import argparse, fnmatch, hashlib, logging, os, queue, sys, threading, time
from datetime import datetime, timezone
import requests
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

log = logging.getLogger("monitor")
IGNORE = ["*.tmp", "*.swp", "*~", "~$*", ".~lock*", "*.part", "*.crdownload", "Thumbs.db", ".DS_Store", "__pycache__", "*.pyc"]

def ignored(path):
    name = os.path.basename(path)
    return any(fnmatch.fnmatch(name, p) for p in IGNORE)

def sha256_file(path, retries=5):
    """SHA-256 of a file; retries because a file may still be locked/being written."""
    for i in range(retries):
        try:
            h = hashlib.sha256()
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(1024 * 1024), b""):
                    h.update(chunk)
            return h.hexdigest()
        except (PermissionError, FileNotFoundError, OSError):
            time.sleep(0.2 * (i + 1))
    return None

def norm(p): return os.path.abspath(p).replace("\\", "/")
def iso(ts=None): return datetime.fromtimestamp(ts or time.time(), tz=timezone.utc).isoformat()

class Api:
    def __init__(self, base, key):
        self.base, self.s = base.rstrip("/"), requests.Session()
        self.s.headers["X-Monitor-Key"] = key
    def config(self): r = self.s.get(f"{self.base}/monitor/config/", timeout=10); r.raise_for_status(); return r.json()
    def baseline(self, path_id, files):
        r = self.s.post(f"{self.base}/monitor/baseline/", json={"path_id": path_id, "files": files}, timeout=120); r.raise_for_status()
    def event(self, payload):
        r = self.s.post(f"{self.base}/monitor/events/", json=payload, timeout=15); r.raise_for_status()

def build_baseline(api, entry):
    """Baseline = hash, name, size, location and timestamp of every file under the path."""
    root, files = entry["path"], []
    targets = []
    if os.path.isfile(root): targets = [root]
    else:
        for d, _, names in os.walk(root):
            targets += [os.path.join(d, n) for n in names]
            if not entry["recursive"]: break
    for p in targets:
        if ignored(p): continue
        h = sha256_file(p)
        if h is None: continue
        st = os.stat(p)
        files.append({"file_path": norm(p), "name": os.path.basename(p), "size": st.st_size, "sha256": h, "file_modified_at": iso(st.st_mtime)})
    api.baseline(entry["id"], files)
    log.info("baseline for %s: %d files", root, len(files))

class Handler(FileSystemEventHandler):
    """Collects raw watchdog events into a queue; the worker debounces and sends them."""
    def __init__(self, q): self.q = q
    def on_created(self, e):  not e.is_directory and self.q.put(("created", e.src_path, None))
    def on_modified(self, e): not e.is_directory and self.q.put(("modified", e.src_path, None))
    def on_deleted(self, e):  not e.is_directory and self.q.put(("deleted", e.src_path, None))
    def on_moved(self, e):    not e.is_directory and self.q.put(("renamed", e.dest_path, e.src_path))

def worker(api, q, stop, debounce=1.0):
    """Debounce: editors fire several events per save. Keep the latest event per file for `debounce` seconds."""
    pending = {}
    while not stop.is_set():
        try:
            etype, path, old = q.get(timeout=0.3)
            if not (ignored(path) or (old and ignored(old))):
                prev = pending.get(norm(path))
                if prev and prev[0][0] == "created" and etype == "modified": etype = "created"                           
                if prev and prev[0][0] == "created" and etype == "deleted": pending.pop(norm(path)); continue
                pending[norm(path)] = ((etype, path, old), time.time())
        except queue.Empty:
            pass
        now = time.time()
        for key in [k for k, (_, t) in pending.items() if now - t >= debounce]:
            (etype, path, old), _ = pending.pop(key)
            payload = {"event_type": etype, "file_path": norm(path), "occurred_at": iso()}
            if old: payload["old_path"] = norm(old)
            if etype != "deleted":
                h = sha256_file(path)
                if h is None: continue
                payload["sha256"] = h
                try: payload["size"] = os.path.getsize(path)
                except OSError: pass
            try:
                api.event(payload); log.info("sent %s %s", etype, payload["file_path"])
            except requests.RequestException as ex:
                log.warning("API unreachable (%s); retrying later", ex)
                pending[key] = ((etype, path, old), now + 4)                          

def sync(api, observer, watches, handler):
    """Fetch config, (re)build requested baselines, and add/remove watches."""
    cfg = {c["path"]: c for c in api.config()}
    for c in cfg.values():
        if c["baseline_requested"] and os.path.exists(c["path"]):
            try: build_baseline(api, c)
            except requests.RequestException as ex: log.warning("baseline failed: %s", ex)
    for path, c in cfg.items():
        if path not in watches and os.path.exists(path):
            watches[path] = observer.schedule(handler, path, recursive=c["recursive"] and os.path.isdir(path)) if os.path.isdir(path) \
                else observer.schedule(handler, os.path.dirname(path) or ".", recursive=False)
            log.info("watching %s", path)
    for path in [p for p in watches if p not in cfg]:
        observer.unschedule(watches.pop(path)); log.info("stopped watching %s", path)

def default_key():
    """--key, else MONITOR_API_KEY, else monitor_key.txt next to the program (or in the current folder)."""
    if os.environ.get("MONITOR_API_KEY"): return os.environ["MONITOR_API_KEY"]
    here = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
    for d in (here, os.getcwd(), os.path.dirname(here)):
        f = os.path.join(d, "monitor_key.txt")
        if os.path.exists(f): return open(f).read().strip()
    return "dev-monitor-key"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default=os.environ.get("FIM_API", "http://localhost:8000/api"))
    ap.add_argument("--key", default=default_key())
    ap.add_argument("--poll", type=float, default=10, help="seconds between config checks")
    ap.add_argument("--debounce", type=float, default=1.0)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    api, q, stop = Api(a.api, a.key), queue.Queue(), threading.Event()
    observer, watches = Observer(), {}
    observer.start()
    threading.Thread(target=worker, args=(api, q, stop, a.debounce), daemon=True).start()
    handler = Handler(q)
    try:
        while True:
            try: sync(api, observer, watches, handler)
            except requests.RequestException as ex: log.warning("cannot reach API: %s", ex)
            time.sleep(a.poll)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set(); observer.stop(); observer.join()

if __name__ == "__main__":
    main()
