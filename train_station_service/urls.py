"""URL configuration for train_station_service project."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/user/", include("user.urls", namespace="user")),
    # Login / logout for the Browsable API
    path("api-auth/", include("rest_framework.urls")),
]
