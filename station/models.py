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
