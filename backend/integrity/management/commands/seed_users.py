from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from integrity.models import Profile

class Command(BaseCommand):
    help = "Create demo Administrator and Monitoring User accounts"
    def handle(self, *a, **kw):
        for name, pw, role, su in [("admin", "Admin@12345", "admin", True), ("monitor", "Monitor@12345", "monitor", False)]:
            u, created = User.objects.get_or_create(username=name, defaults={"is_superuser": su, "is_staff": su})
            if created: u.set_password(pw); u.save()
            Profile.objects.update_or_create(user=u, defaults={"role": role})
            self.stdout.write(f"{name} / {pw} ({role}) {'created' if created else 'exists'}")
