from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from station.models import Station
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

STATION_URL = reverse("station:station-list")
ROUTE_URL = reverse("station:route-list")
TRAIN_URL = reverse("station:train-list")
CREW_URL = reverse("station:crew-list")
TRAIN_TYPE_URL = reverse("station:traintype-list")


class UnauthenticatedCatalogTests(TestCase):
    def test_auth_required(self):
        client = APIClient()

        for url in (STATION_URL, ROUTE_URL, TRAIN_URL, CREW_URL):
            with self.subTest(url=url):
                res = client.get(url)
                self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class AuthenticatedUserCatalogTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(sample_user())

    def test_list_stations(self):
        sample_station(name="Kyiv")
        sample_station(name="Lviv")

        res = self.client.get(STATION_URL)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual([s["name"] for s in res.data], ["Kyiv", "Lviv"])

    def test_filter_stations_by_name(self):
        sample_station(name="Kyiv")
        sample_station(name="Lviv")

        res = self.client.get(STATION_URL, {"name": "kyi"})

        self.assertEqual([s["name"] for s in res.data], ["Kyiv"])

    def test_regular_user_cannot_create_station(self):
        payload = {"name": "Odesa", "latitude": 46.48, "longitude": 30.72}

        res = self.client.post(STATION_URL, payload)

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(Station.objects.exists())

    def test_regular_user_cannot_delete_station(self):
        station = sample_station()

        res = self.client.delete(
            reverse("station:station-detail", args=[station.id])
        )

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_route_list_uses_station_names(self):
        sample_route(
            source=sample_station(name="Kyiv"),
            destination=sample_station(name="Lviv"),
        )

        res = self.client.get(ROUTE_URL)

        self.assertEqual(res.data[0]["source"], "Kyiv")
        self.assertEqual(res.data[0]["destination"], "Lviv")

    def test_route_detail_nests_stations(self):
        route = sample_route(source=sample_station(name="Kyiv"))

        res = self.client.get(reverse("station:route-detail", args=[route.id]))

        self.assertEqual(res.data["source"]["name"], "Kyiv")
        self.assertIn("latitude", res.data["source"])

    def test_filter_routes_by_source_and_destination(self):
        kyiv = sample_station(name="Kyiv")
        lviv = sample_station(name="Lviv")
        odesa = sample_station(name="Odesa")
        sample_route(source=kyiv, destination=lviv)
        sample_route(source=kyiv, destination=odesa)

        res = self.client.get(
            ROUTE_URL, {"source": "kyiv", "destination": "odes"}
        )

        self.assertEqual(len(res.data), 1)
        self.assertEqual(res.data[0]["destination"], "Odesa")

    def test_train_list_shows_type_name_and_capacity(self):
        sample_train(
            cargo_num=9,
            places_in_cargo=54,
            train_type=sample_train_type(name="Intercity+"),
        )

        res = self.client.get(TRAIN_URL)

        self.assertEqual(res.data[0]["train_type"], "Intercity+")
        self.assertEqual(res.data[0]["capacity"], 486)

    def test_filter_trains_by_type_ids(self):
        express = sample_train_type(name="Express")
        night = sample_train_type(name="Night")
        sample_train(name="E-1", train_type=express)
        sample_train(name="N-1", train_type=night)

        res = self.client.get(TRAIN_URL, {"train_type": str(express.id)})

        self.assertEqual([t["name"] for t in res.data], ["E-1"])

    def test_invalid_train_type_filter_returns_400(self):
        res = self.client.get(TRAIN_URL, {"train_type": "abc"})

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_filter_crew_by_name(self):
        sample_crew(first_name="Oksana", last_name="Shevchenko")
        sample_crew(first_name="Taras", last_name="Bondar")

        res = self.client.get(CREW_URL, {"name": "shev"})

        self.assertEqual(len(res.data), 1)
        self.assertEqual(res.data[0]["full_name"], "Oksana Shevchenko")


class AdminCatalogTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(sample_admin())

    def test_admin_creates_station(self):
        payload = {"name": "Odesa", "latitude": 46.48, "longitude": 30.72}

        res = self.client.post(STATION_URL, payload)

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Station.objects.filter(name="Odesa").exists())

    def test_station_coordinates_are_validated(self):
        payload = {"name": "Nowhere", "latitude": 123, "longitude": 30}

        res = self.client.post(STATION_URL, payload)

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("latitude", res.data)

    def test_station_name_must_be_unique(self):
        sample_station(name="Kyiv")
        payload = {"name": "Kyiv", "latitude": 50, "longitude": 30}

        res = self.client.post(STATION_URL, payload)

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_route_source_and_destination_must_differ(self):
        station = sample_station()
        payload = {
            "source": station.id,
            "destination": station.id,
            "distance": 100,
        }

        res = self.client.post(ROUTE_URL, payload)

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("destination", res.data)

    def test_duplicate_route_is_rejected(self):
        route = sample_route()
        payload = {
            "source": route.source_id,
            "destination": route.destination_id,
            "distance": 100,
        }

        res = self.client.post(ROUTE_URL, payload)

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_admin_creates_train(self):
        train_type = sample_train_type()
        payload = {
            "name": "743K",
            "cargo_num": 8,
            "places_in_cargo": 50,
            "train_type": train_type.id,
        }

        res = self.client.post(TRAIN_URL, payload)

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["capacity"], 400)

    def test_train_with_zero_cargos_is_rejected(self):
        payload = {
            "name": "Broken",
            "cargo_num": 0,
            "places_in_cargo": 50,
            "train_type": sample_train_type().id,
        }

        res = self.client.post(TRAIN_URL, payload)

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_admin_creates_train_type_and_crew(self):
        res_type = self.client.post(TRAIN_TYPE_URL, {"name": "Express"})
        res_crew = self.client.post(
            CREW_URL, {"first_name": "Taras", "last_name": "Bondar"}
        )

        self.assertEqual(res_type.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_crew.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_crew.data["full_name"], "Taras Bondar")

    def test_used_station_cannot_be_deleted(self):
        route = sample_route()

        res = self.client.delete(
            reverse("station:station-detail", args=[route.source_id])
        )

        self.assertEqual(res.status_code, status.HTTP_409_CONFLICT)
        self.assertTrue(Station.objects.filter(id=route.source_id).exists())

    def test_unused_station_can_be_deleted(self):
        station = sample_station()

        res = self.client.delete(
            reverse("station:station-detail", args=[station.id])
        )

        self.assertEqual(res.status_code, status.HTTP_204_NO_CONTENT)

    def test_train_used_by_journey_cannot_be_deleted(self):
        journey = sample_journey()

        res = self.client.delete(
            reverse("station:train-detail", args=[journey.train_id])
        )

        self.assertEqual(res.status_code, status.HTTP_409_CONFLICT)
