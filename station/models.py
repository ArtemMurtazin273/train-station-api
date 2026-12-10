from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Station(models.Model):
    name = models.CharField(max_length=255, unique=True)
    latitude = models.FloatField(
        validators=[MinValueValidator(-90), MaxValueValidator(90)]
    )
    longitude = models.FloatField(
        validators=[MinValueValidator(-180), MaxValueValidator(180)]
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Route(models.Model):
    source = models.ForeignKey(
        Station,
        on_delete=models.PROTECT,
        related_name="departing_routes",
    )
    destination = models.ForeignKey(
        Station,
        on_delete=models.PROTECT,
        related_name="arriving_routes",
    )
    distance = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="Distance in kilometers",
    )

    class Meta:
        ordering = ["source__name", "destination__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["source", "destination"],
                name="unique_route_source_destination",
            ),
            models.CheckConstraint(
                condition=~models.Q(source=models.F("destination")),
                name="route_source_differs_from_destination",
            ),
        ]

    def __str__(self):
        return f"{self.source} - {self.destination}"


class TrainType(models.Model):
    name = models.CharField(max_length=255, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Train(models.Model):
    name = models.CharField(max_length=255, unique=True)
    cargo_num = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="Number of cargos (carriages) in the train",
    )
    places_in_cargo = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="Number of seats in each cargo (carriage)",
    )
    train_type = models.ForeignKey(
        TrainType,
        on_delete=models.PROTECT,
        related_name="trains",
    )

    class Meta:
        ordering = ["name"]

    @property
    def capacity(self) -> int:
        return self.cargo_num * self.places_in_cargo

    def __str__(self):
        return self.name


class Crew(models.Model):
    first_name = models.CharField(max_length=255)
    last_name = models.CharField(max_length=255)

    class Meta:
        ordering = ["last_name", "first_name"]
        verbose_name_plural = "crew"

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    def __str__(self):
        return self.full_name


class Journey(models.Model):
    route = models.ForeignKey(
        Route,
        on_delete=models.PROTECT,
        related_name="journeys",
    )
    train = models.ForeignKey(
        Train,
        on_delete=models.PROTECT,
        related_name="journeys",
    )
    crew = models.ManyToManyField(
        Crew,
        blank=True,
        related_name="journeys",
    )
    departure_time = models.DateTimeField()
    arrival_time = models.DateTimeField()

    class Meta:
        ordering = ["departure_time"]
        verbose_name_plural = "journeys"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    arrival_time__gt=models.F("departure_time")
                ),
                name="journey_arrival_after_departure",
            ),
        ]

    @staticmethod
    def validate_times(departure_time, arrival_time, error_to_raise):
        if (
            departure_time
            and arrival_time
            and arrival_time <= departure_time
        ):
            raise error_to_raise(
                {"arrival_time": "Arrival time must be after departure time."}
            )

    @classmethod
    def _overlapping(cls, departure_time, arrival_time, exclude_pk=None):
        """Journeys whose time range intersects the given one."""
        journeys = cls.objects.filter(
            departure_time__lt=arrival_time,
            arrival_time__gt=departure_time,
        )
        if exclude_pk is not None:
            journeys = journeys.exclude(pk=exclude_pk)
        return journeys

    @classmethod
    def validate_train_is_free(
        cls,
        train,
        departure_time,
        arrival_time,
        error_to_raise,
        exclude_pk=None,
    ):
        busy = cls._overlapping(departure_time, arrival_time, exclude_pk)
        if busy.filter(train=train).exists():
            raise error_to_raise(
                {
                    "train": f"Train '{train}' is already assigned "
                    f"to another journey in this period."
                }
            )

    @classmethod
    def validate_crew_is_free(
        cls,
        crew,
        departure_time,
        arrival_time,
        error_to_raise,
        exclude_pk=None,
    ):
        busy = cls._overlapping(departure_time, arrival_time, exclude_pk)
        for member in crew:
            if busy.filter(crew=member).exists():
                raise error_to_raise(
                    {
                        "crew": f"{member.full_name} is already assigned "
                        f"to another journey in this period."
                    }
                )

    def clean(self):
        Journey.validate_times(
            self.departure_time, self.arrival_time, ValidationError
        )
        if self.train_id and self.departure_time and self.arrival_time:
            Journey.validate_train_is_free(
                self.train,
                self.departure_time,
                self.arrival_time,
                ValidationError,
                exclude_pk=self.pk,
            )

    def __str__(self):
        return f"{self.route} ({self.departure_time:%Y-%m-%d %H:%M})"


class Order(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="orders",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Order #{self.pk}"


class Ticket(models.Model):
    cargo = models.PositiveIntegerField()
    seat = models.PositiveIntegerField()
    journey = models.ForeignKey(
        Journey,
        on_delete=models.PROTECT,
        related_name="tickets",
    )
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="tickets",
    )

    class Meta:
        ordering = ["cargo", "seat"]
        constraints = [
            models.UniqueConstraint(
                fields=["journey", "cargo", "seat"],
                name="unique_ticket_per_seat",
            ),
        ]

    @staticmethod
    def validate_ticket(cargo, seat, train, error_to_raise):
        for value, name, limit_name, limit in (
            (cargo, "cargo", "cargo_num", train.cargo_num),
            (seat, "seat", "places_in_cargo", train.places_in_cargo),
        ):
            if not 1 <= value <= limit:
                raise error_to_raise(
                    {
                        name: f"{name} number must be in available range: "
                        f"(1, {limit_name}): (1, {limit})"
                    }
                )

    def clean(self):
        if (
            self.journey_id
            and self.cargo is not None
            and self.seat is not None
        ):
            Ticket.validate_ticket(
                self.cargo,
                self.seat,
                self.journey.train,
                ValidationError,
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.journey} (cargo: {self.cargo}, seat: {self.seat})"
