from django.db.models import ProtectedError, Q
from rest_framework import status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from station.models import Crew, Route, Station, Train, TrainType
from station.permissions import IsAdminOrIfAuthenticatedReadOnly
from station.serializers import (
    CrewSerializer,
    RouteDetailSerializer,
    RouteListSerializer,
    RouteSerializer,
    StationSerializer,
    TrainDetailSerializer,
    TrainListSerializer,
    TrainSerializer,
    TrainTypeSerializer,
)


def params_to_ints(value: str, param_name: str) -> list[int]:
    """Convert a comma-separated string of ids to a list of ints."""
    try:
        return [int(item) for item in value.split(",")]
    except ValueError:
        raise ValidationError(
            {param_name: "Must be a comma-separated list of integers."}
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


class TrainTypeViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    queryset = TrainType.objects.all()
    serializer_class = TrainTypeSerializer
    permission_classes = (IsAdminOrIfAuthenticatedReadOnly,)


class TrainViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    queryset = Train.objects.select_related("train_type")
    serializer_class = TrainSerializer
    permission_classes = (IsAdminOrIfAuthenticatedReadOnly,)

    def get_queryset(self):
        """Filter trains by name and / or train type ids."""
        queryset = self.queryset
        name = self.request.query_params.get("name")
        train_types = self.request.query_params.get("train_type")

        if name:
            queryset = queryset.filter(name__icontains=name)

        if train_types:
            queryset = queryset.filter(
                train_type_id__in=params_to_ints(train_types, "train_type")
            )

        return queryset

    def get_serializer_class(self):
        if self.action == "list":
            return TrainListSerializer

        if self.action == "retrieve":
            return TrainDetailSerializer

        return TrainSerializer


class CrewViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    queryset = Crew.objects.all()
    serializer_class = CrewSerializer
    permission_classes = (IsAdminOrIfAuthenticatedReadOnly,)

    def get_queryset(self):
        """Filter crew members by first or last name."""
        queryset = self.queryset
        name = self.request.query_params.get("name")

        if name:
            queryset = queryset.filter(
                Q(first_name__icontains=name) | Q(last_name__icontains=name)
            )

        return queryset
