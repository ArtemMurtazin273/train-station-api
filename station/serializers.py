from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers

from station.models import (
    Crew,
    Journey,
    Order,
    Route,
    Station,
    Ticket,
    Train,
    TrainType,
)


class StationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Station
        fields = ("id", "name", "latitude", "longitude")


class RouteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Route
        fields = ("id", "source", "destination", "distance")

    def validate(self, attrs):
        data = super().validate(attrs)
        source = attrs.get("source", getattr(self.instance, "source", None))
        destination = attrs.get(
            "destination", getattr(self.instance, "destination", None)
        )
        if source and destination and source == destination:
            raise serializers.ValidationError(
                {"destination": "Destination must differ from source."}
            )
        return data


class RouteListSerializer(RouteSerializer):
    source = serializers.SlugRelatedField(slug_field="name", read_only=True)
    destination = serializers.SlugRelatedField(
        slug_field="name", read_only=True
    )


class RouteDetailSerializer(RouteSerializer):
    source = StationSerializer(read_only=True)
    destination = StationSerializer(read_only=True)


class TrainTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = TrainType
        fields = ("id", "name")


class TrainSerializer(serializers.ModelSerializer):
    class Meta:
        model = Train
        fields = (
            "id",
            "name",
            "cargo_num",
            "places_in_cargo",
            "capacity",
            "train_type",
        )


class TrainListSerializer(TrainSerializer):
    train_type = serializers.SlugRelatedField(
        slug_field="name", read_only=True
    )


class TrainDetailSerializer(TrainSerializer):
    train_type = TrainTypeSerializer(read_only=True)


class CrewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Crew
        fields = ("id", "first_name", "last_name", "full_name")


class JourneySerializer(serializers.ModelSerializer):
    class Meta:
        model = Journey
        fields = (
            "id",
            "route",
            "train",
            "crew",
            "departure_time",
            "arrival_time",
        )

    def validate(self, attrs):
        data = super().validate(attrs)
        instance = self.instance

        # On partial updates fall back to the values stored in the database
        departure_time = attrs.get(
            "departure_time", getattr(instance, "departure_time", None)
        )
        arrival_time = attrs.get(
            "arrival_time", getattr(instance, "arrival_time", None)
        )
        train = attrs.get("train", getattr(instance, "train", None))
        crew = attrs.get("crew", instance.crew.all() if instance else [])
        exclude_pk = instance.pk if instance else None

        Journey.validate_times(
            departure_time, arrival_time, serializers.ValidationError
        )
        if departure_time and arrival_time:
            if train:
                Journey.validate_train_is_free(
                    train,
                    departure_time,
                    arrival_time,
                    serializers.ValidationError,
                    exclude_pk=exclude_pk,
                )
            Journey.validate_crew_is_free(
                crew,
                departure_time,
                arrival_time,
                serializers.ValidationError,
                exclude_pk=exclude_pk,
            )
        return data


class JourneyBriefSerializer(serializers.ModelSerializer):
    """Compact human-readable journey representation."""

    route = serializers.StringRelatedField(read_only=True)
    source = serializers.CharField(source="route.source.name", read_only=True)
    destination = serializers.CharField(
        source="route.destination.name", read_only=True
    )
    train = serializers.SlugRelatedField(slug_field="name", read_only=True)
    train_type = serializers.CharField(
        source="train.train_type.name", read_only=True
    )

    class Meta:
        model = Journey
        fields = (
            "id",
            "route",
            "source",
            "destination",
            "train",
            "train_type",
            "departure_time",
            "arrival_time",
        )


class JourneyListSerializer(JourneyBriefSerializer):
    tickets_available = serializers.IntegerField(read_only=True)

    class Meta(JourneyBriefSerializer.Meta):
        fields = JourneyBriefSerializer.Meta.fields + ("tickets_available",)


class TicketSeatsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ("cargo", "seat")


class JourneyDetailSerializer(JourneySerializer):
    route = RouteDetailSerializer(read_only=True)
    train = TrainDetailSerializer(read_only=True)
    crew = CrewSerializer(many=True, read_only=True)
    taken_places = TicketSeatsSerializer(
        source="tickets", many=True, read_only=True
    )
    tickets_available = serializers.IntegerField(read_only=True)

    class Meta(JourneySerializer.Meta):
        fields = JourneySerializer.Meta.fields + (
            "taken_places",
            "tickets_available",
        )


class TicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ("id", "cargo", "seat", "journey")

    def validate(self, attrs):
        data = super().validate(attrs)
        journey = attrs["journey"]

        Ticket.validate_ticket(
            attrs["cargo"],
            attrs["seat"],
            journey.train,
            serializers.ValidationError,
        )
        if journey.departure_time <= timezone.now():
            raise serializers.ValidationError(
                {
                    "journey": "Tickets cannot be bought for a journey "
                    "that has already departed."
                }
            )
        return data


class TicketListSerializer(TicketSerializer):
    journey = JourneyBriefSerializer(read_only=True)


class OrderSerializer(serializers.ModelSerializer):
    tickets = TicketSerializer(many=True, read_only=False, allow_empty=False)

    class Meta:
        model = Order
        fields = ("id", "tickets", "created_at")

    def validate_tickets(self, tickets):
        seen = set()
        for ticket in tickets:
            place = (ticket["journey"].pk, ticket["cargo"], ticket["seat"])
            if place in seen:
                raise serializers.ValidationError(
                    f"Duplicate ticket in the order: cargo {place[1]}, "
                    f"seat {place[2]}."
                )
            seen.add(place)
        return tickets

    def create(self, validated_data):
        tickets_data = validated_data.pop("tickets")
        try:
            with transaction.atomic():
                order = Order.objects.create(**validated_data)
                for ticket_data in tickets_data:
                    Ticket.objects.create(order=order, **ticket_data)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(
                serializers.as_serializer_error(exc)
            )
        except IntegrityError:
            # Another customer has just bought one of these seats
            raise serializers.ValidationError(
                {"tickets": "One or more selected seats are already taken."}
            )
        return order


class OrderListSerializer(OrderSerializer):
    tickets = TicketListSerializer(many=True, read_only=True)
