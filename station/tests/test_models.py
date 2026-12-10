from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from station.models import Journey, Order, Route, Ticket
from station.tests.factories import (
    sample_journey,
    sample_route,
    sample_station,
    sample_train,
    sample_user,
)


class RouteModelTests(TestCase):
    def test_str(self):
        route = sample_route(
            source=sample_station(name="Kyiv"),
            destination=sample_station(name="Lviv"),
        )

        self.assertEqual(str(route), "Kyiv - Lviv")

    def test_source_must_differ_from_destination(self):
        station = sample_station()

        with self.assertRaises(IntegrityError), transaction.atomic():
            Route.objects.create(
                source=station, destination=station, distance=10
            )

    def test_route_is_unique_per_direction(self):
        route = sample_route()

        with self.assertRaises(IntegrityError), transaction.atomic():
            Route.objects.create(
                source=route.source,
                destination=route.destination,
                distance=1,
            )

    def test_opposite_direction_is_allowed(self):
        route = sample_route()

        Route.objects.create(
            source=route.destination, destination=route.source, distance=540
        )

        self.assertEqual(Route.objects.count(), 2)


class TrainModelTests(TestCase):
    def test_capacity(self):
        train = sample_train(cargo_num=9, places_in_cargo=54)

        self.assertEqual(train.capacity, 486)


class JourneyModelTests(TestCase):
    def setUp(self):
        self.journey = sample_journey()

    def test_arrival_must_be_after_departure(self):
        journey = Journey(
            route=self.journey.route,
            train=sample_train(),
            departure_time=self.journey.departure_time,
            arrival_time=self.journey.departure_time,
        )

        with self.assertRaises(ValidationError) as ctx:
            journey.full_clean()

        self.assertIn("arrival_time", ctx.exception.message_dict)

    def test_train_cannot_have_overlapping_journeys(self):
        overlapping = Journey(
            route=self.journey.route,
            train=self.journey.train,
            departure_time=self.journey.departure_time + timedelta(hours=1),
            arrival_time=self.journey.arrival_time + timedelta(hours=1),
        )

        with self.assertRaises(ValidationError) as ctx:
            overlapping.full_clean()

        self.assertIn("train", ctx.exception.message_dict)

    def test_train_can_depart_right_after_previous_arrival(self):
        next_journey = Journey(
            route=self.journey.route,
            train=self.journey.train,
            departure_time=self.journey.arrival_time,
            arrival_time=self.journey.arrival_time + timedelta(hours=5),
        )

        next_journey.full_clean()

    def test_journey_can_be_edited_without_conflicting_with_itself(self):
        self.journey.full_clean()

    def test_db_rejects_arrival_before_departure(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Journey.objects.create(
                route=self.journey.route,
                train=sample_train(),
                departure_time=self.journey.arrival_time,
                arrival_time=self.journey.departure_time,
            )


class TicketModelTests(TestCase):
    def setUp(self):
        self.journey = sample_journey(
            train=sample_train(cargo_num=3, places_in_cargo=10)
        )
        self.order = Order.objects.create(user=sample_user())

    def create_ticket(self, cargo, seat):
        return Ticket.objects.create(
            journey=self.journey, order=self.order, cargo=cargo, seat=seat
        )

    def test_valid_ticket_is_created(self):
        ticket = self.create_ticket(cargo=3, seat=10)

        self.assertEqual(ticket.cargo, 3)

    def test_cargo_out_of_range_is_rejected(self):
        for cargo in (0, 4):
            with self.subTest(cargo=cargo):
                with self.assertRaises(ValidationError) as ctx:
                    self.create_ticket(cargo=cargo, seat=1)
                self.assertIn("cargo", ctx.exception.message_dict)

    def test_seat_out_of_range_is_rejected(self):
        for seat in (0, 11):
            with self.subTest(seat=seat):
                with self.assertRaises(ValidationError) as ctx:
                    self.create_ticket(cargo=1, seat=seat)
                self.assertIn("seat", ctx.exception.message_dict)

    def test_same_seat_cannot_be_sold_twice(self):
        self.create_ticket(cargo=1, seat=1)

        with self.assertRaises(ValidationError):
            self.create_ticket(cargo=1, seat=1)

    def test_same_seat_on_another_journey_is_allowed(self):
        self.create_ticket(cargo=1, seat=1)
        next_day = timedelta(days=1)
        other = sample_journey(
            train=self.journey.train,
            route=self.journey.route,
            departure_time=self.journey.arrival_time + next_day,
            arrival_time=self.journey.arrival_time + next_day
            + timedelta(hours=2),
        )

        Ticket.objects.create(journey=other, order=self.order, cargo=1, seat=1)

        self.assertEqual(Ticket.objects.count(), 2)
