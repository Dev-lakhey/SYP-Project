from django.contrib import admin
from .models import Profile, MonitoredPath, BaselineFile, FileEvent, Alert
for m in (Profile, MonitoredPath, BaselineFile, FileEvent, Alert): admin.site.register(m)
