from django.urls import include, path
from rest_framework import routers

from station.views import RouteViewSet, StationViewSet

router = routers.DefaultRouter()
router.register("stations", StationViewSet)
router.register("routes", RouteViewSet)

urlpatterns = [path("", include(router.urls))]

app_name = "station"
