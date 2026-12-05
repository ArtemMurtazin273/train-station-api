from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from station.models import Journey, Order, Ticket
from station.tests.factories import (
    sample_admin,
    sample_crew,
    sample_journey,
    sample_route,
    sample_station,
    sample_train,
    sample_train_type,
    sample_user,
)

JOURNEY_URL = reverse("station:journey-list")


def detail_url(journey_id):
    return reverse("station:journey-detail", args=[journey_id])


class PublicJourneyApiTests(TestCase):
    def test_auth_required(self):
        res = APIClient().get(JOURNEY_URL)

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class AuthenticatedJourneyApiTests(TestCase):
    def setUp(self):
        self.user = sample_user()
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_list_is_paginated_and_ordered_by_departure(self):
        later = sample_journey(
            departure_time=timezone.now() + timedelta(days=3),
            arrival_time=timezone.now() + timedelta(days=3, hours=2),
        )
        sooner = sample_journey()

        res = self.client.get(JOURNEY_URL)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["count"], 2)
        ids = [item["id"] for item in res.data["results"]]
        self.assertEqual(ids, [sooner.id, later.id])

    def test_page_size_can_be_changed(self):
        for _ in range(3):
            sample_journey()

        res = self.client.get(JOURNEY_URL, {"page_size": 2})

        self.assertEqual(len(res.data["results"]), 2)
        self.assertIsNotNone(res.data["next"])

    def test_list_contains_readable_fields_and_free_places(self):
        route = sample_route(
            source=sample_station(name="Kyiv"),
            destination=sample_station(name="Lviv"),
        )
        train = sample_train(
            name="743K",
            cargo_num=3,
            places_in_cargo=10,
            train_type=sample_train_type(name="Intercity"),
        )
        journey = sample_journey(route=route, train=train)
        order = Order.objects.create(user=self.user)
        Ticket.objects.create(journey=journey, order=order, cargo=1, seat=1)
        Ticket.objects.create(journey=journey, order=order, cargo=1, seat=2)

        res = self.client.get(JOURNEY_URL)

        item = res.data["results"][0]
        self.assertEqual(item["source"], "Kyiv")
        self.assertEqual(item["destination"], "Lviv")
        self.assertEqual(item["train"], "743K")
        self.assertEqual(item["train_type"], "Intercity")
        self.assertEqual(item["tickets_available"], 28)

    def test_filter_by_source_and_destination(self):
        kyiv = sample_station(name="Kyiv")
        lviv = sample_station(name="Lviv")
        odesa = sample_station(name="Odesa")
        wanted = sample_journey(
            route=sample_route(source=kyiv, destination=lviv)
        )
        sample_journey(route=sample_route(source=kyiv, destination=odesa))
        sample_journey(route=sample_route(source=lviv, destination=kyiv))

        res = self.client.get(
            JOURNEY_URL, {"source": "kyiv", "destination": "lviv"}
        )

        self.assertEqual([i["id"] for i in res.data["results"]], [wanted.id])

    def test_filter_by_date(self):
        day = (timezone.now() + timedelta(days=5)).replace(
            hour=10, minute=0, second=0, microsecond=0
        )
        wanted = sample_journey(
            departure_time=day, arrival_time=day + timedelta(hours=3)
        )
        sample_journey()

        res = self.client.get(JOURNEY_URL, {"date": day.date().isoformat()})

        self.assertEqual([i["id"] for i in res.data["results"]], [wanted.id])

    def test_invalid_date_returns_400(self):
        res = self.client.get(JOURNEY_URL, {"date": "10-12-2026"})

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("date", res.data)

    def test_filter_by_train_type(self):
        express = sample_train_type(name="Express")
        wanted = sample_journey(train=sample_train(train_type=express))
        sample_journey()

        res = self.client.get(JOURNEY_URL, {"train_type": str(express.id)})

        self.assertEqual([i["id"] for i in res.data["results"]], [wanted.id])

    def test_detail_shows_crew_taken_places_and_availability(self):
        crew = sample_crew(first_name="Oksana", last_name="Shevchenko")
        train = sample_train(cargo_num=2, places_in_cargo=5)
        journey = sample_journey(train=train, crew=[crew])
        order = Order.objects.create(user=self.user)
        Ticket.objects.create(journey=journey, order=order, cargo=2, seat=4)

        res = self.client.get(detail_url(journey.id))

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["crew"][0]["full_name"], "Oksana Shevchenko")
        self.assertEqual(res.data["taken_places"], [{"cargo": 2, "seat": 4}])
        self.assertEqual(res.data["tickets_available"], 9)
        self.assertEqual(res.data["train"]["capacity"], 10)

    def test_regular_user_cannot_create_journey(self):
        res = self.client.post(JOURNEY_URL, {})

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)


class AdminJourneyApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(sample_admin())
        self.route = sample_route()
        self.train = sample_train()
        self.departure = timezone.now() + timedelta(days=2)
        self.arrival = self.departure + timedelta(hours=5)

    def payload(self, **overrides):
        data = {
            "route": self.route.id,
            "train": self.train.id,
            "departure_time": self.departure.isoformat(),
            "arrival_time": self.arrival.isoformat(),
        }
        data.update(overrides)
        return data

    def test_create_journey_with_crew(self):
        crew = [sample_crew(), sample_crew()]

        res = self.client.post(
            JOURNEY_URL,
            self.payload(crew=[member.id for member in crew]),
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        journey = Journey.objects.get(id=res.data["id"])
        self.assertEqual(journey.crew.count(), 2)

    def test_arrival_before_departure_is_rejected(self):
        res = self.client.post(
            JOURNEY_URL,
            self.payload(arrival_time=self.departure.isoformat()),
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("arrival_time", res.data)

    def test_train_cannot_be_in_two_journeys_at_once(self):
        sample_journey(
            train=self.train,
            departure_time=self.departure - timedelta(hours=1),
            arrival_time=self.departure + timedelta(hours=1),
        )

        res = self.client.post(JOURNEY_URL, self.payload(), format="json")

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("train", res.data)

    def test_crew_member_cannot_be_in_two_journeys_at_once(self):
        member = sample_crew()
        sample_journey(
            crew=[member],
            departure_time=self.departure,
            arrival_time=self.arrival,
        )

        res = self.client.post(
            JOURNEY_URL, self.payload(crew=[member.id]), format="json"
        )

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("crew", res.data)
        self.assertEqual(Journey.objects.count(), 1)

    def test_partial_update_keeps_own_schedule_valid(self):
        journey = sample_journey(
            train=self.train,
            departure_time=self.departure,
            arrival_time=self.arrival,
        )
        member = sample_crew()

        res = self.client.patch(
            detail_url(journey.id), {"crew": [member.id]}, format="json"
        )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(list(journey.crew.all()), [member])

    def test_partial_update_cannot_create_overlap(self):
        sample_journey(
            train=self.train,
            departure_time=self.departure,
            arrival_time=self.arrival,
        )
        later = sample_journey(
            train=self.train,
            departure_time=self.arrival + timedelta(hours=1),
            arrival_time=self.arrival + timedelta(hours=3),
        )

        res = self.client.patch(
            detail_url(later.id),
            {"departure_time": self.departure.isoformat()},
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_journey_with_tickets_cannot_be_deleted(self):
        journey = sample_journey(train=self.train)
        order = Order.objects.create(user=sample_user())
        Ticket.objects.create(journey=journey, order=order, cargo=1, seat=1)

        res = self.client.delete(detail_url(journey.id))

        self.assertEqual(res.status_code, status.HTTP_409_CONFLICT)
        self.assertTrue(Journey.objects.filter(id=journey.id).exists())
