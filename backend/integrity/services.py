"""Core integrity logic: compare an incoming event with the baseline."""
from django.utils.dateparse import parse_datetime
from django.utils import timezone
from .models import MonitoredPath, BaselineFile, FileEvent, Alert

def find_monitored_path(file_path):
    """Return the most specific active MonitoredPath that contains file_path."""
    norm = file_path.replace("\\", "/")
    best = None
    for mp in MonitoredPath.objects.filter(active=True):
        root = mp.path.replace("\\", "/").rstrip("/")
        if norm == root or norm.startswith(root + "/"):
            if best is None or len(mp.path) > len(best.path):
                best = mp
    return best

def process_event(data):
    """Record an event, compare the hash with the baseline and raise an alert if needed."""
    etype = data["event_type"]
    path = data["file_path"]
    new_hash = data.get("sha256", "") or ""
    mp = find_monitored_path(path) or find_monitored_path(data.get("old_path", "") or path)
    occurred = parse_datetime(str(data.get("occurred_at", ""))) or timezone.now()
    base = BaselineFile.objects.filter(file_path=path).first()
    if etype == FileEvent.RENAMED and data.get("old_path"):
        base = BaselineFile.objects.filter(file_path=data["old_path"]).first()
    baseline_hash = base.sha256 if base else ""

    hash_changed = bool(new_hash and baseline_hash and new_hash != baseline_hash)
    violation, severity, message = False, "info", ""
    name = path.replace("\\", "/").rsplit("/", 1)[-1]
    if etype == FileEvent.MODIFIED:
        if base and hash_changed:
            violation, severity = True, "critical"
            message = f"Integrity violation: content of {name} changed (SHA-256 differs from baseline)."
        elif not base:
            violation, severity = True, "warning"
            message = f"{name} was modified but has no baseline."
                                                                        
    elif etype == FileEvent.DELETED:
        if base:
            violation, severity, message = True, "critical", f"Baseline file {name} was deleted."
    elif etype == FileEvent.RENAMED:
        if base:
            violation, severity, message = True, "warning", f"Baseline file renamed: {data.get('old_path')} -> {path}."
    elif etype == FileEvent.CREATED:
        violation, severity, message = True, "warning", f"New file {name} appeared in a monitored location."

    ev = FileEvent.objects.create(
        monitored_path=mp, event_type=etype, file_path=path, old_path=data.get("old_path", "") or "",
        baseline_hash=baseline_hash, new_hash=new_hash, size=data.get("size"),
        hash_changed=hash_changed, is_violation=violation, occurred_at=occurred)
    if violation:
        Alert.objects.create(event=ev, message=message, severity=severity)
    return ev
