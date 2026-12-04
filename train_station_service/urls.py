"""URL configuration for train_station_service project."""
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="station:api-root")),
    path("admin/", admin.site.urls),
    path("api/station/", include("station.urls", namespace="station")),
    path("api/user/", include("user.urls", namespace="user")),
    # Login / logout for the Browsable API
    path("api-auth/", include("rest_framework.urls")),
]
