from rest_framework import serializers

from station.models import (
    Crew,
    Journey,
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
