import csv
from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.db.models import Count, Q
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from datetime import datetime, time, timedelta
from rest_framework import viewsets, mixins, status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from .models import MonitoredPath, BaselineFile, FileEvent, Alert, Profile
from .permissions import IsAdminRole, IsAdminOrReadOnly, HasMonitorKey, is_admin
from .serializers import (MonitoredPathSerializer, BaselineFileSerializer, FileEventSerializer, AlertSerializer,
                          IngestSerializer, BaselineUploadSerializer, RegisterSerializer,
                          PasswordResetRequestSerializer, PasswordResetConfirmSerializer)
from .services import process_event

def role_of(user):
    return "admin" if is_admin(user) else "monitor"

class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"
    def post(self, request):
        user = authenticate(username=request.data.get("username", ""), password=request.data.get("password", ""))
        if not user:
            return Response({"detail": "Invalid username or password."}, status=400)
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key, "username": user.username, "role": role_of(user)})

class RegisterView(APIView):
    """Public sign-up for basic users (role = Monitoring User). Administrators are never created here."""
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"
    def post(self, request):
        s = RegisterSerializer(data=request.data); s.is_valid(raise_exception=True)
        d = s.validated_data
        with transaction.atomic():
            user = User.objects.create_user(d["username"], d["email"], d["password"])                            
            Profile.objects.create(user=user, role=Profile.MONITOR)
        token = Token.objects.create(user=user)
        return Response({"token": token.key, "username": user.username, "role": "monitor"}, status=201)

class PasswordResetRequestView(APIView):
    """Sends a one-time reset link. The reply is identical whether or not the e-mail is registered
    so the endpoint cannot be used to discover which e-mails have accounts."""
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_reset"
    GENERIC = {"detail": "If an account with that e-mail exists, a password reset link has been sent."}
    def post(self, request):
        s = PasswordResetRequestSerializer(data=request.data); s.is_valid(raise_exception=True)
        email = s.validated_data["email"]
        for user in User.objects.filter(email__iexact=email, is_active=True):
            if not user.has_usable_password(): continue
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            link = f"{settings.FRONTEND_URL}/?reset_uid={uid}&reset_token={default_token_generator.make_token(user)}"
            minutes = settings.PASSWORD_RESET_TIMEOUT // 60
            try:
                send_mail("File Logger password reset",
                          f"Hello {user.username},\n\nWe received a request to reset your File Logger password.\n"
                          f"Open this link to choose a new password (valid for {minutes} minutes):\n\n{link}\n\n"
                          "If you did not ask for this, you can ignore this e-mail; your password will not change.\n",
                          settings.DEFAULT_FROM_EMAIL, [user.email])
            except Exception:
                pass                                                
        return Response(self.GENERIC)

class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_reset_confirm"
    BAD = {"detail": "This reset link is invalid or has expired. Please request a new one."}
    def post(self, request):
        s = PasswordResetConfirmSerializer(data=request.data); s.is_valid(raise_exception=True)
        d = s.validated_data
        try: user = User.objects.get(pk=force_str(urlsafe_base64_decode(d["uid"])), is_active=True)
        except (User.DoesNotExist, ValueError, TypeError, OverflowError): return Response(self.BAD, status=400)
        if not default_token_generator.check_token(user, d["token"]): return Response(self.BAD, status=400)
        try: validate_password(d["password"], user)
        except DjangoValidationError as e: return Response({"password": list(e.messages)}, status=400)
        user.set_password(d["password"]); user.save(update_fields=["password"])                              
        Token.objects.filter(user=user).delete()                                   
        return Response({"detail": "Your password has been changed. You can now sign in."})

class LogoutView(APIView):
    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response(status=204)

class MeView(APIView):
    def get(self, request):
        return Response({"username": request.user.username, "role": role_of(request.user)})

class MonitoredPathViewSet(viewsets.ModelViewSet):
    queryset = MonitoredPath.objects.all()
    serializer_class = MonitoredPathSerializer
    permission_classes = [IsAdminOrReadOnly]
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, baseline_requested=True)
    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def rebuild_baseline(self, request, pk=None):
        mp = self.get_object(); mp.baseline_requested = True; mp.save(update_fields=["baseline_requested"])
        return Response({"detail": "Baseline rebuild requested; the monitor will pick it up shortly."})

class BaselineViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = BaselineFileSerializer
    def get_queryset(self):
        qs = BaselineFile.objects.all()
        pid = self.request.query_params.get("path"); q = self.request.query_params.get("q")
        if pid: qs = qs.filter(monitored_path_id=pid)
        if q: qs = qs.filter(file_path__icontains=q)
        return qs

def _day_range(value, end=False):
    """Accept YYYY-MM-DD or ISO datetime; return aware datetime or None."""
    if not value: return None
    dt = parse_datetime(value)
    if dt is None:
        d = parse_date(value)
        if d is None: return None
        dt = datetime.combine(d, time.max if end else time.min)
    return timezone.make_aware(dt) if timezone.is_naive(dt) else dt

def filter_events(qs, p):
    if p.get("event_type"): qs = qs.filter(event_type=p["event_type"])
    if p.get("violation") in ("1", "true"): qs = qs.filter(is_violation=True)
    if p.get("q"): qs = qs.filter(Q(file_path__icontains=p["q"]) | Q(old_path__icontains=p["q"]))
    a, b = _day_range(p.get("from")), _day_range(p.get("to"), end=True)
    if a: qs = qs.filter(occurred_at__gte=a)
    if b: qs = qs.filter(occurred_at__lte=b)
    return qs

class EventViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = FileEventSerializer
    def get_queryset(self):
        return filter_events(FileEvent.objects.select_related("alert"), self.request.query_params)

class AlertViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AlertSerializer
    def get_queryset(self):
        qs = Alert.objects.select_related("event")
        ack = self.request.query_params.get("acknowledged")
        if ack in ("0", "false"): qs = qs.filter(acknowledged=False)
        if ack in ("1", "true"): qs = qs.filter(acknowledged=True)
        return qs
    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def acknowledge(self, request, pk=None):
        a = self.get_object(); a.acknowledged = True; a.acknowledged_by = request.user; a.save()
        return Response(AlertSerializer(a).data)

class DashboardView(APIView):
    def get(self, request):
        since = timezone.now() - timedelta(days=7)
        recent = FileEvent.objects.filter(occurred_at__gte=since)
        by_type = {r["event_type"]: r["n"] for r in recent.values("event_type").annotate(n=Count("id"))}
        daily = {}
        for e in recent.values_list("occurred_at", flat=True):
            k = e.date().isoformat(); daily[k] = daily.get(k, 0) + 1
        return Response({
            "monitored_paths": MonitoredPath.objects.filter(active=True).count(),
            "baseline_files": BaselineFile.objects.count(),
            "events_7d": recent.count(),
            "violations_7d": recent.filter(is_violation=True).count(),
            "open_alerts": Alert.objects.filter(acknowledged=False).count(),
            "events_by_type": by_type,
            "events_per_day": [{"date": k, "count": v} for k, v in sorted(daily.items())],
            "recent_events": FileEventSerializer(FileEvent.objects.select_related("alert")[:8], many=True).data,
            "recent_alerts": AlertSerializer(Alert.objects.select_related("event").filter(acknowledged=False)[:5], many=True).data,
        })

class ReportView(APIView):
    """File-integrity events for a selected period. ?from=&to=&export=csv"""
    def get(self, request):
        qs = filter_events(FileEvent.objects.select_related("alert"), request.query_params)
        if request.query_params.get("export") == "csv":
            resp = HttpResponse(content_type="text/csv")
            resp["Content-Disposition"] = 'attachment; filename="integrity_report.csv"'
            w = csv.writer(resp)
            w.writerow(["time", "event", "file", "old_path", "baseline_sha256", "new_sha256", "hash_changed", "violation", "alert"])
            for e in qs:
                w.writerow([e.occurred_at.isoformat(), e.event_type, e.file_path, e.old_path, e.baseline_hash, e.new_hash,
                            e.hash_changed, e.is_violation, e.alert.message if hasattr(e, "alert") else ""])
            return resp
        by_type = {r["event_type"]: r["n"] for r in qs.values("event_type").annotate(n=Count("id"))}
        top = list(qs.values("file_path").annotate(n=Count("id")).order_by("-n")[:10])
        return Response({"total": qs.count(), "violations": qs.filter(is_violation=True).count(),
                         "by_type": by_type, "top_files": top,
                         "events": FileEventSerializer(qs[:500], many=True).data})

                                                                   
class MonitorBase(APIView):
    authentication_classes = []
    permission_classes = [HasMonitorKey]

class MonitorConfigView(MonitorBase):
    def get(self, request):
        paths = MonitoredPath.objects.filter(active=True)
        return Response([{"id": p.id, "path": p.path, "recursive": p.recursive,
                          "baseline_requested": p.baseline_requested} for p in paths])

class MonitorBaselineView(MonitorBase):
    def post(self, request):
        s = BaselineUploadSerializer(data=request.data); s.is_valid(raise_exception=True)
        mp = MonitoredPath.objects.filter(pk=s.validated_data["path_id"]).first()
        if not mp: return Response({"detail": "Unknown path"}, status=404)
        BaselineFile.objects.filter(monitored_path=mp).delete()
        BaselineFile.objects.bulk_create([BaselineFile(monitored_path=mp, **f) for f in s.validated_data["files"]])
        mp.baseline_requested = False; mp.save(update_fields=["baseline_requested"])
        return Response({"baseline_files": len(s.validated_data["files"])}, status=201)

class MonitorIngestView(MonitorBase):
    def post(self, request):
        s = IngestSerializer(data=request.data); s.is_valid(raise_exception=True)
        data = dict(s.validated_data)
        if "occurred_at" in data: data["occurred_at"] = data["occurred_at"].isoformat()
        ev = process_event(data)
        return Response(FileEventSerializer(ev).data, status=201)
