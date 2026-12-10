from django.contrib.auth.models import User
from django.test import override_settings
from rest_framework.test import APITestCase
from .models import Profile, MonitoredPath, BaselineFile, FileEvent, Alert

H1, H2 = "a" * 64, "b" * 64
KEY = {"HTTP_X_MONITOR_KEY": "dev-monitor-key"}

class Base(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user("admin", password="pw12345678"); Profile.objects.create(user=self.admin, role="admin")
        self.mon = User.objects.create_user("mon", password="pw12345678"); Profile.objects.create(user=self.mon, role="monitor")
        self.mp = MonitoredPath.objects.create(path="/data/docs")
        BaselineFile.objects.create(monitored_path=self.mp, file_path="/data/docs/a.txt", name="a.txt", size=3, sha256=H1)
    def login(self, name):
        r = self.client.post("/api/auth/login/", {"username": name, "password": "pw12345678"}, format="json")
        self.client.credentials(HTTP_AUTHORIZATION="Token " + r.data["token"]); return r
    def ingest(self, **kw):
        return self.client.post("/api/monitor/events/", kw, format="json", **KEY)

class IngestLogic(Base):
    def test_modified_hash_differs_is_critical_violation(self):
        r = self.ingest(event_type="modified", file_path="/data/docs/a.txt", sha256=H2, size=5)
        self.assertEqual(r.status_code, 201); self.assertTrue(r.data["hash_changed"]); self.assertTrue(r.data["is_violation"])
        self.assertEqual(Alert.objects.get().severity, "critical")
    def test_modified_same_hash_is_not_violation(self):
        r = self.ingest(event_type="modified", file_path="/data/docs/a.txt", sha256=H1)
        self.assertFalse(r.data["is_violation"]); self.assertEqual(Alert.objects.count(), 0)
    def test_deleted_baseline_file_alerts(self):
        r = self.ingest(event_type="deleted", file_path="/data/docs/a.txt")
        self.assertTrue(r.data["is_violation"]); self.assertEqual(r.data["baseline_hash"], H1)
    def test_created_and_renamed(self):
        self.assertTrue(self.ingest(event_type="created", file_path="/data/docs/new.txt", sha256=H2).data["is_violation"])
        r = self.ingest(event_type="renamed", file_path="/data/docs/b.txt", old_path="/data/docs/a.txt", sha256=H1)
        self.assertTrue(r.data["is_violation"]); self.assertEqual(r.data["monitored_path"], self.mp.id)
    def test_monitor_key_required(self):
        r = self.client.post("/api/monitor/events/", {"event_type": "created", "file_path": "/x"}, format="json")
        self.assertEqual(r.status_code, 403)

class BaselineUpload(Base):
    def test_upload_replaces_baseline_and_clears_request(self):
        files = [{"file_path": "/data/docs/z.txt", "name": "z.txt", "size": 1, "sha256": H2}]
        r = self.client.post("/api/monitor/baseline/", {"path_id": self.mp.id, "files": files}, format="json", **KEY)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(list(BaselineFile.objects.values_list("file_path", flat=True)), ["/data/docs/z.txt"])
        self.mp.refresh_from_db(); self.assertFalse(self.mp.baseline_requested)

class Roles(Base):
    def test_login_and_role(self):
        self.assertEqual(self.login("admin").data["role"], "admin")
        self.assertEqual(self.login("mon").data["role"], "monitor")
    def test_bad_login(self):
        r = self.client.post("/api/auth/login/", {"username": "admin", "password": "nope"}, format="json")
        self.assertEqual(r.status_code, 400)
    def test_monitoring_user_cannot_manage_paths(self):
        self.login("mon")
        self.assertEqual(self.client.get("/api/paths/").status_code, 200)
        self.assertEqual(self.client.post("/api/paths/", {"path": "/x"}, format="json").status_code, 403)
    def test_admin_can_add_path_and_ack_alert(self):
        self.login("admin")
        self.assertEqual(self.client.post("/api/paths/", {"path": "/new"}, format="json").status_code, 201)
        self.ingest(event_type="deleted", file_path="/data/docs/a.txt")
        a = Alert.objects.get()
        self.assertEqual(self.client.post(f"/api/alerts/{a.id}/acknowledge/").status_code, 200)
        self.login("mon")
        self.assertEqual(self.client.post(f"/api/alerts/{a.id}/acknowledge/").status_code, 403)
    def test_unauthenticated_blocked(self):
        self.assertEqual(self.client.get("/api/events/").status_code, 401)

class DashboardReports(Base):
    def test_dashboard_and_report(self):
        self.ingest(event_type="modified", file_path="/data/docs/a.txt", sha256=H2)
        self.ingest(event_type="created", file_path="/data/docs/n.txt", sha256=H2)
        self.login("mon")
        d = self.client.get("/api/dashboard/").data
        self.assertEqual(d["events_7d"], 2); self.assertEqual(d["open_alerts"], 2); self.assertEqual(d["baseline_files"], 1)
        r = self.client.get("/api/reports/?from=2020-01-01&to=2099-01-01").data
        self.assertEqual(r["total"], 2); self.assertEqual(r["violations"], 2)
        self.assertEqual(self.client.get("/api/reports/?from=2020-01-01&to=2020-01-02").data["total"], 0)
        csvr = self.client.get("/api/reports/?export=csv")
        self.assertEqual(csvr["Content-Type"], "text/csv"); self.assertIn("a.txt", csvr.content.decode())
    def test_event_filters(self):
        self.ingest(event_type="modified", file_path="/data/docs/a.txt", sha256=H2)
        self.ingest(event_type="created", file_path="/data/docs/n.txt", sha256=H2)
        self.login("mon")
        self.assertEqual(self.client.get("/api/events/?event_type=created").data["count"], 1)
        self.assertEqual(self.client.get("/api/events/?q=a.txt").data["count"], 1)

from django.core import mail
from django.contrib.auth.tokens import default_token_generator
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django.core.cache import cache

GOOD = {"username": "newbie", "email": "new@example.com", "password": "Sturdy#Pass99", "password_confirm": "Sturdy#Pass99"}

class Registration(APITestCase):
    def setUp(self): cache.clear()
    def test_register_creates_basic_user_and_signs_in(self):
        r = self.client.post("/api/auth/register/", GOOD, format="json")
        self.assertEqual(r.status_code, 201); self.assertEqual(r.data["role"], "monitor")
        u = User.objects.get(username="newbie")
        self.assertFalse(u.is_staff or u.is_superuser); self.assertEqual(u.profile.role, "monitor"); self.assertTrue(u.check_password(GOOD["password"]))
        self.client.credentials(HTTP_AUTHORIZATION="Token " + r.data["token"])
        self.assertEqual(self.client.get("/api/auth/me/").data["role"], "monitor")
        self.assertEqual(self.client.post("/api/paths/", {"path": "/x"}, format="json").status_code, 403)
    def test_cannot_self_assign_admin(self):
        r = self.client.post("/api/auth/register/", {**GOOD, "role": "admin", "is_superuser": True, "is_staff": True}, format="json")
        self.assertEqual(r.status_code, 201); self.assertEqual(r.data["role"], "monitor")
        self.assertFalse(User.objects.get(username="newbie").is_superuser)
    def test_validation(self):
        for bad, field in [({"password_confirm": "different"}, "password_confirm"), ({"password": "short", "password_confirm": "short"}, "password"),
                           ({"password": "password123", "password_confirm": "password123"}, "password"), ({"email": "nope"}, "email"),
                           ({"username": "a b"}, "username")]:
            r = self.client.post("/api/auth/register/", {**GOOD, **bad}, format="json")
            self.assertEqual(r.status_code, 400, bad); self.assertIn(field, r.data)
        self.assertEqual(User.objects.count(), 0)
    def test_duplicates_case_insensitive(self):
        self.client.post("/api/auth/register/", GOOD, format="json")
        self.assertIn("username", self.client.post("/api/auth/register/", {**GOOD, "username": "NEWBIE", "email": "x@example.com"}, format="json").data)
        self.assertIn("email", self.client.post("/api/auth/register/", {**GOOD, "username": "other", "email": "NEW@example.com"}, format="json").data)

class PasswordRecovery(APITestCase):
    def setUp(self):
        cache.clear()
        self.u = User.objects.create_user("bob", "bob@example.com", "OldPass#1234"); Profile.objects.create(user=self.u, role="monitor")
    def link_params(self):
        body = mail.outbox[-1].body; q = body.split("/?")[1].split()[0]
        return dict(p.split("=") for p in q.split("&"))
    def confirm(self, **kw):
        t = self.link_params() if "uid" not in kw else {}
        data = {"uid": t.get("reset_uid"), "token": t.get("reset_token"), "password": "Brand#New8842", "password_confirm": "Brand#New8842", **kw}
        return self.client.post("/api/auth/password-reset/confirm/", data, format="json")
    def test_full_flow(self):
        r = self.client.post("/api/auth/password-reset/", {"email": "BOB@example.com"}, format="json")
        self.assertEqual(r.status_code, 200); self.assertEqual(len(mail.outbox), 1); self.assertEqual(mail.outbox[0].to, ["bob@example.com"])
        old_token = self.client.post("/api/auth/login/", {"username": "bob", "password": "OldPass#1234"}, format="json").data["token"]
        self.assertEqual(self.confirm().status_code, 200)
        self.u.refresh_from_db(); self.assertTrue(self.u.check_password("Brand#New8842"))
        self.client.credentials(HTTP_AUTHORIZATION="Token " + old_token)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)                            
        self.client.credentials()
        self.assertEqual(self.client.post("/api/auth/login/", {"username": "bob", "password": "Brand#New8842"}, format="json").status_code, 200)
    def test_link_is_single_use(self):
        self.client.post("/api/auth/password-reset/", {"email": "bob@example.com"}, format="json")
        t = self.link_params()
        self.assertEqual(self.confirm().status_code, 200)
        self.assertEqual(self.client.post("/api/auth/password-reset/confirm/", {"uid": t["reset_uid"], "token": t["reset_token"],
                         "password": "Another#Pass77", "password_confirm": "Another#Pass77"}, format="json").status_code, 400)
    def test_unknown_email_same_reply_and_no_mail(self):
        a = self.client.post("/api/auth/password-reset/", {"email": "ghost@example.com"}, format="json")
        b = self.client.post("/api/auth/password-reset/", {"email": "bob@example.com"}, format="json")
        self.assertEqual((a.status_code, a.data), (b.status_code, b.data)); self.assertEqual(len(mail.outbox), 1)
    def test_bad_token_and_weak_password_rejected(self):
        uid = urlsafe_base64_encode(force_bytes(self.u.pk))
        r = self.client.post("/api/auth/password-reset/confirm/", {"uid": uid, "token": "bad-token", "password": "Brand#New8842", "password_confirm": "Brand#New8842"}, format="json")
        self.assertEqual(r.status_code, 400)
        tok = default_token_generator.make_token(self.u)
        r = self.client.post("/api/auth/password-reset/confirm/", {"uid": uid, "token": tok, "password": "12345678", "password_confirm": "12345678"}, format="json")
        self.assertEqual(r.status_code, 400); self.u.refresh_from_db(); self.assertTrue(self.u.check_password("OldPass#1234"))
        r = self.client.post("/api/auth/password-reset/confirm/", {"uid": uid, "token": tok, "password": "Brand#New8842", "password_confirm": "nope"}, format="json")
        self.assertEqual(r.status_code, 400)
    def test_inactive_user_gets_no_mail(self):
        self.u.is_active = False; self.u.save()
        self.client.post("/api/auth/password-reset/", {"email": "bob@example.com"}, format="json"); self.assertEqual(len(mail.outbox), 0)
    @override_settings(PASSWORD_RESET_TIMEOUT=-1)
    def test_expired_link(self):
        self.client.post("/api/auth/password-reset/", {"email": "bob@example.com"}, format="json")
        self.assertEqual(self.confirm().status_code, 400)
