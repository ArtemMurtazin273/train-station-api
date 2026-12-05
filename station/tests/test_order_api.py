from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from station.models import Order, Ticket
from station.tests.factories import (
    sample_journey,
    sample_route,
    sample_station,
    sample_train,
    sample_user,
)

ORDER_URL = reverse("station:order-list")


def ticket(journey, cargo, seat):
    return {"journey": journey.id, "cargo": cargo, "seat": seat}


class PublicOrderApiTests(TestCase):
    def test_auth_required(self):
        client = APIClient()

        self.assertEqual(
            client.get(ORDER_URL).status_code, status.HTTP_401_UNAUTHORIZED
        )
        self.assertEqual(
            client.post(ORDER_URL, {}).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )


class AuthenticatedOrderApiTests(TestCase):
    def setUp(self):
        self.user = sample_user()
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.journey = sample_journey(
            train=sample_train(cargo_num=3, places_in_cargo=10)
        )

    def post_order(self, tickets):
        return self.client.post(ORDER_URL, {"tickets": tickets}, format="json")

    def test_create_order_with_several_tickets(self):
        res = self.post_order(
            [ticket(self.journey, 1, 1), ticket(self.journey, 1, 2)]
        )

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(id=res.data["id"])
        self.assertEqual(order.user, self.user)
        self.assertEqual(order.tickets.count(), 2)
        self.assertEqual(len(res.data["tickets"]), 2)

    def test_booking_reduces_available_tickets(self):
        self.post_order([ticket(self.journey, 2, 5)])

        res = self.client.get(
            reverse("station:journey-detail", args=[self.journey.id])
        )

        self.assertEqual(res.data["tickets_available"], 29)
        self.assertEqual(res.data["taken_places"], [{"cargo": 2, "seat": 5}])

    def test_order_without_tickets_is_rejected(self):
        res = self.post_order([])

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Order.objects.exists())

    def test_cargo_out_of_range_is_rejected(self):
        res = self.post_order([ticket(self.journey, 4, 1)])

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Order.objects.exists())

    def test_seat_out_of_range_is_rejected(self):
        res = self.post_order([ticket(self.journey, 1, 11)])

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_zero_seat_is_rejected(self):
        res = self.post_order([ticket(self.journey, 1, 0)])

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_taken_seat_cannot_be_bought_again(self):
        self.post_order([ticket(self.journey, 1, 1)])

        other = APIClient()
        other.force_authenticate(sample_user())
        res = other.post(
            ORDER_URL,
            {"tickets": [ticket(self.journey, 1, 1)]},
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Ticket.objects.count(), 1)

    def test_duplicate_seats_in_one_order_are_rejected(self):
        res = self.post_order(
            [ticket(self.journey, 1, 1), ticket(self.journey, 1, 1)]
        )

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Order.objects.exists())

    def test_one_bad_ticket_cancels_whole_order(self):
        res = self.post_order(
            [ticket(self.journey, 1, 1), ticket(self.journey, 9, 9)]
        )

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Order.objects.exists())
        self.assertFalse(Ticket.objects.exists())

    def test_same_seat_on_different_journeys_in_one_order(self):
        other = sample_journey(
            train=sample_train(cargo_num=3, places_in_cargo=10)
        )

        res = self.post_order(
            [ticket(self.journey, 1, 1), ticket(other, 1, 1)]
        )

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

    def test_cannot_buy_ticket_for_departed_journey(self):
        past = timezone.now() - timedelta(hours=2)
        departed = sample_journey(
            train=sample_train(),
            departure_time=past,
            arrival_time=past + timedelta(hours=1),
        )

        res = self.post_order([ticket(departed, 1, 1)])

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Ticket.objects.exists())

    def test_unknown_journey_is_rejected(self):
        res = self.post_order([{"journey": 9999, "cargo": 1, "seat": 1}])

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_shows_only_own_orders_with_readable_journey(self):
        route = sample_route(
            source=sample_station(name="Kyiv"),
            destination=sample_station(name="Lviv"),
        )
        journey = sample_journey(route=route)
        self.post_order([ticket(journey, 1, 1)])
        stranger = Order.objects.create(user=sample_user())
        Ticket.objects.create(
            journey=self.journey, order=stranger, cargo=1, seat=1
        )

        res = self.client.get(ORDER_URL)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["count"], 1)
        first_ticket = res.data["results"][0]["tickets"][0]
        self.assertEqual(first_ticket["journey"]["source"], "Kyiv")
        self.assertEqual(first_ticket["journey"]["destination"], "Lviv")

    def test_cannot_open_someone_elses_order(self):
        stranger = Order.objects.create(user=sample_user())

        res = self.client.get(
            reverse("station:order-detail", args=[stranger.id])
        )

        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_orders_cannot_be_modified_or_deleted(self):
        res = self.post_order([ticket(self.journey, 1, 1)])
        url = reverse("station:order-detail", args=[res.data["id"]])

        self.assertEqual(
            self.client.delete(url).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.patch(url, {}).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
