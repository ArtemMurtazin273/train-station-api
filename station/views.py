from datetime import datetime

from django.db.models import Count, F, ProtectedError, Q
from rest_framework import mixins, status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from station.models import (
    Crew,
    Journey,
    Order,
    Route,
    Station,
    Train,
    TrainType,
)
from station.pagination import StandardResultsSetPagination
from station.permissions import IsAdminOrIfAuthenticatedReadOnly
from station.serializers import (
    CrewSerializer,
    JourneyDetailSerializer,
    JourneyListSerializer,
    JourneySerializer,
    OrderListSerializer,
    OrderSerializer,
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


class JourneyViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    queryset = (
        Journey.objects.select_related(
            "route__source", "route__destination", "train__train_type"
        )
        .prefetch_related("crew")
        .annotate(
            tickets_available=(
                F("train__cargo_num") * F("train__places_in_cargo")
                - Count("tickets", distinct=True)
            )
        )
        # Meta.ordering is ignored for aggregated queries, so set it here
        .order_by("departure_time", "id")
    )
    serializer_class = JourneySerializer
    permission_classes = (IsAdminOrIfAuthenticatedReadOnly,)
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        """Filter journeys by stations, departure date and train type."""
        params = self.request.query_params
        source = params.get("source")
        destination = params.get("destination")
        date = params.get("date")
        train_types = params.get("train_type")

        queryset = self.queryset

        if self.action == "retrieve":
            queryset = queryset.prefetch_related("tickets")

        if source:
            queryset = queryset.filter(route__source__name__icontains=source)

        if destination:
            queryset = queryset.filter(
                route__destination__name__icontains=destination
            )

        if date:
            try:
                parsed_date = datetime.strptime(date, "%Y-%m-%d").date()
            except ValueError:
                raise ValidationError(
                    {"date": "Invalid date. Use the YYYY-MM-DD format."}
                )
            queryset = queryset.filter(departure_time__date=parsed_date)

        if train_types:
            queryset = queryset.filter(
                train__train_type_id__in=params_to_ints(
                    train_types, "train_type"
                )
            )

        return queryset

    def get_serializer_class(self):
        if self.action == "list":
            return JourneyListSerializer

        if self.action == "retrieve":
            return JourneyDetailSerializer

        return JourneySerializer


class OrderViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Order.objects.prefetch_related(
        "tickets__journey__route__source",
        "tickets__journey__route__destination",
        "tickets__journey__train__train_type",
    )
    serializer_class = OrderSerializer
    pagination_class = StandardResultsSetPagination
    permission_classes = (IsAuthenticated,)

    def get_queryset(self):
        """Users can only see their own orders."""
        return self.queryset.filter(user=self.request.user)

    def get_serializer_class(self):
        if self.action in ("list", "retrieve"):
            return OrderListSerializer

        return OrderSerializer

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
