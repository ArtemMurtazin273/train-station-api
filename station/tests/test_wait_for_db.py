from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db.utils import OperationalError
from django.test import SimpleTestCase

COMMAND = "station.management.commands.wait_for_db"


class WaitForDbCommandTests(SimpleTestCase):
    def fake_connections(self, side_effect):
        connection = MagicMock()
        connection.ensure_connection.side_effect = side_effect
        connections = MagicMock()
        connections.__getitem__.return_value = connection
        return connections, connection

    @patch(f"{COMMAND}.time.sleep")
    def test_returns_immediately_when_db_is_available(self, sleep):
        connections, connection = self.fake_connections([None])

        with patch(f"{COMMAND}.connections", connections):
            call_command("wait_for_db")

        self.assertEqual(connection.ensure_connection.call_count, 1)
        sleep.assert_not_called()

    @patch(f"{COMMAND}.time.sleep")
    def test_retries_until_db_is_available(self, sleep):
        errors = [OperationalError, OperationalError, OperationalError, None]
        connections, connection = self.fake_connections(errors)

        with patch(f"{COMMAND}.connections", connections):
            call_command("wait_for_db")

        self.assertEqual(connection.ensure_connection.call_count, 4)
        self.assertEqual(sleep.call_count, 3)

    @patch(f"{COMMAND}.time.sleep")
    def test_fails_after_timeout(self, sleep):
        connections, _ = self.fake_connections(OperationalError)

        with patch(f"{COMMAND}.connections", connections):
            with self.assertRaises(CommandError):
                call_command("wait_for_db", timeout=0)
