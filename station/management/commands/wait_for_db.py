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
            except OperationalError as exc:
                # Show WHY the connection failed (wrong password, unknown
                # host, ...) instead of hiding it behind a generic message
                reason = (str(exc).strip().splitlines() or [""])[0]
                if time.monotonic() >= deadline:
                    raise CommandError(
                        f"Database is unavailable after "
                        f"{options['timeout']} seconds. "
                        f"Last error: {reason}"
                    )
                self.stdout.write(
                    f"Database unavailable ({reason}), waiting 1 second..."
                )
                time.sleep(1)

        self.stdout.write(self.style.SUCCESS("Database available!"))
