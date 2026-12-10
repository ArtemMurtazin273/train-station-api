from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from station.models import Crew, Journey, Route, Station, Train, TrainType

STATIONS = (
    ("Kyiv", 50.4501, 30.5234),
    ("Lviv", 49.8397, 24.0297),
    ("Odesa", 46.4825, 30.7233),
    ("Kharkiv", 49.9935, 36.2304),
    ("Dnipro", 48.4647, 35.0462),
    ("Ivano-Frankivsk", 48.9226, 24.7111),
    ("Uzhhorod", 48.6208, 22.2879),
)

# (source, destination, distance in km) - every route exists both ways
ROUTES = (
    ("Kyiv", "Lviv", 540),
    ("Kyiv", "Odesa", 480),
    ("Kyiv", "Kharkiv", 480),
    ("Kyiv", "Dnipro", 480),
    ("Kyiv", "Ivano-Frankivsk", 560),
    ("Lviv", "Uzhhorod", 270),
)

TRAIN_TYPES = ("Intercity+", "Intercity", "Express", "Night Express")

# (name, train type, cargos, seats in a cargo)
TRAINS = (
    ("IC+ 701", "Intercity+", 9, 48),
    ("IC+ 702", "Intercity+", 9, 48),
    ("IC 743", "Intercity", 10, 54),
    ("EX 091", "Express", 12, 54),
    ("NE 049", "Night Express", 14, 36),
)

CREW = (
    ("Oksana", "Shevchenko"),
    ("Taras", "Bondar"),
    ("Iryna", "Kovalenko"),
    ("Andrii", "Melnyk"),
    ("Mariia", "Tkachenko"),
    ("Volodymyr", "Lysenko"),
    ("Olena", "Kravchenko"),
    ("Dmytro", "Savchenko"),
)

# (source, destination, train, "HH:MM" departure, duration in minutes,
#  indexes of crew members). Nothing overlaps for the same train or crew.
TIMETABLE = (
    ("Kyiv", "Lviv", "IC+ 701", "07:00", 330, (0, 1)),
    ("Lviv", "Kyiv", "IC+ 701", "14:00", 330, (0, 1)),
    ("Kyiv", "Odesa", "IC+ 702", "08:00", 420, (2, 3)),
    ("Odesa", "Kyiv", "IC+ 702", "17:00", 420, (2, 3)),
    ("Kyiv", "Kharkiv", "NE 049", "22:00", 390, (4, 5)),
    ("Kyiv", "Dnipro", "EX 091", "09:00", 360, (6,)),
    ("Lviv", "Uzhhorod", "IC 743", "10:00", 270, (7,)),
)

DEMO_ADMIN = ("admin@train-station.com", "adminpass123")
DEMO_USER = ("user@train-station.com", "userpass123")


class Command(BaseCommand):
    """Fill the database with demo data (safe to run several times)."""

    help = "Create demo stations, trains, journeys and users"  # noqa: VNE003

    def add_arguments(self, parser):
        parser.add_argument(
            "--days",
            type=int,
            default=7,
            help="How many upcoming days of journeys to create (default: 7)",
        )
        parser.add_argument(
            "--no-users",
            action="store_true",
            help="Do not create the demo admin and demo user accounts",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        stations = {
            name: Station.objects.get_or_create(
                name=name, defaults={"latitude": lat, "longitude": lon}
            )[0]
            for name, lat, lon in STATIONS
        }
        routes = {}
        for source, destination, distance in ROUTES:
            for start, end in ((source, destination), (destination, source)):
                routes[(start, end)] = Route.objects.get_or_create(
                    source=stations[start],
                    destination=stations[end],
                    defaults={"distance": distance},
                )[0]

        train_types = {
            name: TrainType.objects.get_or_create(name=name)[0]
            for name in TRAIN_TYPES
        }
        trains = {
            name: Train.objects.get_or_create(
                name=name,
                defaults={
                    "train_type": train_types[type_name],
                    "cargo_num": cargo_num,
                    "places_in_cargo": places,
                },
            )[0]
            for name, type_name, cargo_num, places in TRAINS
        }
        crew = [
            Crew.objects.get_or_create(first_name=first, last_name=last)[0]
            for first, last in CREW
        ]

        created = 0
        today = timezone.now().replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        for day in range(1, options["days"] + 1):
            for source, dest, train, at, minutes, members in TIMETABLE:
                hour, minute = map(int, at.split(":"))
                departure = today + timedelta(
                    days=day, hours=hour, minutes=minute
                )
                journey, is_new = Journey.objects.get_or_create(
                    route=routes[(source, dest)],
                    train=trains[train],
                    departure_time=departure,
                    defaults={
                        "arrival_time": departure + timedelta(minutes=minutes)
                    },
                )
                if is_new:
                    journey.crew.set([crew[index] for index in members])
                    created += 1

        self.stdout.write(
            self.style.SUCCESS(f"Demo data is ready ({created} new journeys).")
        )

        if not options["no_users"]:
            self._create_users()

    def _create_users(self):
        user_model = get_user_model()
        email, password = DEMO_ADMIN
        if not user_model.objects.filter(email=email).exists():
            user_model.objects.create_superuser(email, password)
        email, password = DEMO_USER
        if not user_model.objects.filter(email=email).exists():
            user_model.objects.create_user(email, password)

        self.stdout.write("Demo accounts (for local use only):")
        self.stdout.write(f"  admin: {DEMO_ADMIN[0]} / {DEMO_ADMIN[1]}")
        self.stdout.write(f"  user:  {DEMO_USER[0]} / {DEMO_USER[1]}")
