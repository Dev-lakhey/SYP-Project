"""File Logger server: backend API + dashboard in one program (also the PyInstaller entry point).

Creates next to the program on first run: db.sqlite3, secret_key.txt, monitor_key.txt
"""
import argparse, os, secrets, sys, threading, time, webbrowser
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
APP_DIR = Path(sys.executable).parent if FROZEN else Path(__file__).resolve().parent
BUNDLE = Path(getattr(sys, "_MEIPASS", APP_DIR))

def persisted(name, env=None):
    """Read a secret from env or a file in APP_DIR, creating it on first run."""
    if env and os.environ.get(env): return os.environ[env]
    f = APP_DIR / name
    if not f.exists(): f.write_text(secrets.token_urlsafe(32))
    return f.read_text().strip()

def main():
    ap = argparse.ArgumentParser(description="File Logger server")
    ap.add_argument("--host", default="127.0.0.1", help="use 0.0.0.0 to allow other computers")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()

    os.environ.setdefault("FIM_DATA_DIR", str(APP_DIR))
    os.environ.setdefault("DJANGO_DEBUG", "0")
    os.environ["DJANGO_SECRET_KEY"] = persisted("secret_key.txt", "DJANGO_SECRET_KEY")
    os.environ["MONITOR_API_KEY"] = persisted("monitor_key.txt", "MONITOR_API_KEY")
    front = BUNDLE / "frontend_dist"
    if not front.exists(): front = APP_DIR.parent / "frontend" / "dist"
    os.environ.setdefault("FIM_FRONTEND_DIR", str(front))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "fimsite.settings")
    os.environ.setdefault("FRONTEND_URL", f"http://localhost:{a.port}")                                
    os.environ.setdefault("CORS_ORIGINS", f"http://localhost:{a.port}")

    import django
    django.setup()
    from django.core.management import call_command
    call_command("migrate", interactive=False, verbosity=0)
    from django.contrib.auth.models import User
    if not User.objects.exists():
        call_command("seed_users")
        print("\nFirst run: default accounts created. CHANGE THESE PASSWORDS.\n")
    from django.core.wsgi import get_wsgi_application
    from waitress import serve
    url = f"http://localhost:{a.port}"
    print(f"File Logger running at {url}   (Ctrl+C to stop)")
    print(f"Monitor key is stored in: {APP_DIR / 'monitor_key.txt'}")
    if not a.no_browser:
        threading.Thread(target=lambda: (time.sleep(1.5), webbrowser.open(url)), daemon=True).start()
    serve(get_wsgi_application(), host=a.host, port=a.port, threads=8)

if __name__ == "__main__":
    main()
