import itertools
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone

from station.models import (
    Crew,
    Journey,
    Route,
    Station,
    Train,
    TrainType,
)

_counter = itertools.count(1)


def sample_user(**params):
    number = next(_counter)
    defaults = {"email": f"user{number}@example.com", "password": "testpass1"}
    defaults.update(params)
    return get_user_model().objects.create_user(**defaults)


def sample_admin(**params):
    number = next(_counter)
    defaults = {"email": f"admin{number}@example.com", "password": "testpass1"}
    defaults.update(params)
    return get_user_model().objects.create_superuser(**defaults)


def sample_station(**params):
    number = next(_counter)
    defaults = {
        "name": f"Station {number}",
        "latitude": 50.45,
        "longitude": 30.52,
    }
    defaults.update(params)
    return Station.objects.create(**defaults)


def sample_route(**params):
    defaults = {"distance": 540}
    defaults.setdefault("source", params.get("source") or sample_station())
    defaults.setdefault(
        "destination", params.get("destination") or sample_station()
    )
    defaults.update(params)
    return Route.objects.create(**defaults)


def sample_train_type(**params):
    defaults = {"name": f"Type {next(_counter)}"}
    defaults.update(params)
    return TrainType.objects.create(**defaults)


def sample_train(**params):
    defaults = {
        "name": f"Train {next(_counter)}",
        "cargo_num": 3,
        "places_in_cargo": 10,
    }
    defaults.update(params)
    if "train_type" not in defaults:
        defaults["train_type"] = sample_train_type()
    return Train.objects.create(**defaults)


def sample_crew(**params):
    defaults = {"first_name": "Ivan", "last_name": f"Petrenko{next(_counter)}"}
    defaults.update(params)
    return Crew.objects.create(**defaults)


def sample_journey(**params):
    """Create a journey departing tomorrow and lasting six hours."""
    departure = timezone.now() + timedelta(days=1)
    defaults = {
        "departure_time": departure,
        "arrival_time": departure + timedelta(hours=6),
    }
    defaults.update(params)
    if "route" not in defaults:
        defaults["route"] = sample_route()
    if "train" not in defaults:
        defaults["train"] = sample_train()
    crew = defaults.pop("crew", [])
    journey = Journey.objects.create(**defaults)
    journey.crew.set(crew)
    return journey
