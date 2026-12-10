from django.conf import settings
from rest_framework.permissions import BasePermission, SAFE_METHODS

def is_admin(user):
    return bool(user and user.is_authenticated and (user.is_superuser or getattr(getattr(user, "profile", None), "role", "") == "admin"))

class IsAdminRole(BasePermission):
    def has_permission(self, request, view): return is_admin(request.user)

class IsAdminOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated): return False
        return request.method in SAFE_METHODS or is_admin(request.user)

class HasMonitorKey(BasePermission):
    def has_permission(self, request, view):
        return request.headers.get("X-Monitor-Key") == settings.MONITOR_API_KEY
