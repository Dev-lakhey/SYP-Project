import os
from pathlib import Path
from django.contrib import admin
from django.http import FileResponse, Http404
from django.urls import path, include, re_path
from django.views.static import serve

urlpatterns = [path("admin/", admin.site.urls), path("api/", include("integrity.urls"))]

                                                                                          
FRONT = os.environ.get("FIM_FRONTEND_DIR")
if FRONT and (Path(FRONT) / "index.html").exists():
    def index(request):
        return FileResponse(open(Path(FRONT) / "index.html", "rb"), content_type="text/html")
    urlpatterns += [
        re_path(r"^assets/(?P<path>.*)$", serve, {"document_root": str(Path(FRONT) / "assets")}),
        path("", index),
    ]
