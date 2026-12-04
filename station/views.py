from django.db.models import ProtectedError
from rest_framework import status, viewsets
from rest_framework.response import Response

from station.models import Route, Station
from station.permissions import IsAdminOrIfAuthenticatedReadOnly
from station.serializers import (
    RouteDetailSerializer,
    RouteListSerializer,
    RouteSerializer,
    StationSerializer,
)


class ProtectedDeleteMixin:
    """Answer 409 instead of crashing when a referenced object is deleted."""

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {
                    "detail": "This object is used by other objects "
                    "and cannot be deleted."
                },
                status=status.HTTP_409_CONFLICT,
            )


class StationViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    queryset = Station.objects.all()
    serializer_class = StationSerializer
    permission_classes = (IsAdminOrIfAuthenticatedReadOnly,)

    def get_queryset(self):
        """Filter stations by name (case-insensitive, partial match)."""
        queryset = self.queryset
        name = self.request.query_params.get("name")

        if name:
            queryset = queryset.filter(name__icontains=name)

        return queryset


class RouteViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    queryset = Route.objects.select_related("source", "destination")
    serializer_class = RouteSerializer
    permission_classes = (IsAdminOrIfAuthenticatedReadOnly,)

    def get_queryset(self):
        """Filter routes by source / destination station name."""
        queryset = self.queryset
        source = self.request.query_params.get("source")
        destination = self.request.query_params.get("destination")

        if source:
            queryset = queryset.filter(source__name__icontains=source)

        if destination:
            queryset = queryset.filter(
                destination__name__icontains=destination
            )

        return queryset

    def get_serializer_class(self):
        if self.action == "list":
            return RouteListSerializer

        if self.action == "retrieve":
            return RouteDetailSerializer

        return RouteSerializer
