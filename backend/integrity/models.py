from django.conf import settings
from django.db import models

class Profile(models.Model):
    ADMIN, MONITOR = "admin", "monitor"
    ROLES = [(ADMIN, "Administrator"), (MONITOR, "Monitoring User")]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=10, choices=ROLES, default=MONITOR)
    def __str__(self): return f"{self.user.username} ({self.role})"

class MonitoredPath(models.Model):
    """A file or folder the administrator chose to monitor."""
    path = models.CharField(max_length=1024, unique=True)
    recursive = models.BooleanField(default=True)
    active = models.BooleanField(default=True)
    baseline_requested = models.BooleanField(default=True)                                     
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["path"]

class BaselineFile(models.Model):
    """Trusted original state of a file."""
    monitored_path = models.ForeignKey(MonitoredPath, on_delete=models.CASCADE, related_name="baseline_files")
    file_path = models.CharField(max_length=2048, db_index=True)
    name = models.CharField(max_length=512)
    size = models.BigIntegerField()
    sha256 = models.CharField(max_length=64)
    file_modified_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["file_path"]
        unique_together = [("monitored_path", "file_path")]

class FileEvent(models.Model):
    CREATED, MODIFIED, DELETED, RENAMED = "created", "modified", "deleted", "renamed"
    TYPES = [(CREATED, "Created"), (MODIFIED, "Modified"), (DELETED, "Deleted"), (RENAMED, "Renamed")]
    monitored_path = models.ForeignKey(MonitoredPath, null=True, on_delete=models.SET_NULL, related_name="events")
    event_type = models.CharField(max_length=10, choices=TYPES, db_index=True)
    file_path = models.CharField(max_length=2048, db_index=True)
    old_path = models.CharField(max_length=2048, blank=True)                    
    baseline_hash = models.CharField(max_length=64, blank=True)
    new_hash = models.CharField(max_length=64, blank=True)
    size = models.BigIntegerField(null=True)
    hash_changed = models.BooleanField(default=False)
    is_violation = models.BooleanField(default=False, db_index=True)
    occurred_at = models.DateTimeField(db_index=True)
    class Meta: ordering = ["-occurred_at", "-id"]

class Alert(models.Model):
    SEVERITIES = [("info", "Info"), ("warning", "Warning"), ("critical", "Critical")]
    event = models.OneToOneField(FileEvent, on_delete=models.CASCADE, related_name="alert")
    message = models.CharField(max_length=1024)
    severity = models.CharField(max_length=10, choices=SEVERITIES, default="warning")
    acknowledged = models.BooleanField(default=False)
    acknowledged_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["-created_at", "-id"]
