import time

from django.core.management.base import BaseCommand, CommandError
from django.db import connections
from django.db.utils import OperationalError


class Command(BaseCommand):
    """Pause execution until the default database is available."""

    help = "Wait until the database accepts connections"  # noqa: VNE003

    def add_arguments(self, parser):
        parser.add_argument(
            "--timeout",
            type=int,
            default=60,
            help="Seconds to wait before giving up (default: 60)",
        )

    def handle(self, *args, **options):
        self.stdout.write("Waiting for database...")
        deadline = time.monotonic() + options["timeout"]

        while True:
            try:
                connections["default"].ensure_connection()
                break
            except OperationalError:
                if time.monotonic() >= deadline:
                    raise CommandError(
                        f"Database is unavailable after "
                        f"{options['timeout']} seconds."
                    )
                self.stdout.write("Database unavailable, waiting 1 second...")
                time.sleep(1)

        self.stdout.write(self.style.SUCCESS("Database available!"))
