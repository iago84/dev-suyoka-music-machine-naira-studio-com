"""URL configuration for the NAIRA license service."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from core import views

urlpatterns = [
    path("i18n/", include("django.conf.urls.i18n")),
    path("admin/", admin.site.urls),
    # robots.txt FUERA de i18n_patterns (AGENTS.md regla 9).
    path("robots.txt", views.robots_txt, name="robots_txt"),
    path("health", views.health, name="health"),
    # API publica (versionada en la ruta).
    path("api/v1/", include("catalog.urls")),
    path("api/v1/", include("licensing.urls")),
    path("api/v1/", include("releases.urls")),
    path("api/v1/", include("accounts.urls")),
    path("", views.index, name="index"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
