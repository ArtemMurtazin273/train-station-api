from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase

from station.models import Journey, Route, Station


def run_seed(*args):
    call_command("seed_demo_data", *args, stdout=StringIO())


class SeedDemoDataTests(TestCase):
    def test_creates_data_and_accounts(self):
        run_seed()

        self.assertEqual(Station.objects.count(), 7)
        self.assertEqual(Route.objects.count(), 12)
        self.assertEqual(Journey.objects.count(), 7 * 7)
        user_model = get_user_model()
        self.assertTrue(
            user_model.objects.get(email="admin@train-station.com").is_staff
        )
        self.assertFalse(
            user_model.objects.get(email="user@train-station.com").is_staff
        )

    def test_is_idempotent(self):
        run_seed()
        run_seed()

        self.assertEqual(Journey.objects.count(), 7 * 7)
        self.assertEqual(get_user_model().objects.count(), 2)

    def test_generated_journeys_are_valid_and_conflict_free(self):
        run_seed()

        for journey in Journey.objects.prefetch_related("crew"):
            journey.full_clean()
            Journey.validate_crew_is_free(
                journey.crew.all(),
                journey.departure_time,
                journey.arrival_time,
                ValidationError,
                exclude_pk=journey.pk,
            )

    def test_no_users_option(self):
        run_seed("--no-users")

        self.assertEqual(get_user_model().objects.count(), 0)

    def test_days_option(self):
        run_seed("--days", "2", "--no-users")

        self.assertEqual(Journey.objects.count(), 2 * 7)
