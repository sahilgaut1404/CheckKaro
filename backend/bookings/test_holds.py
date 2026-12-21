from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.db import connection, connections
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from events.models import Event
from events.serializers import EventSerializer
from .models import Booking


class HoldFixture:
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username="buyer")
        self.other = get_user_model().objects.create_user(username="second")
        self.event = Event.objects.create(
            event_code="HOLD1", name="Live", venue="Delhi", category="Concert",
            date_time=timezone.now() + timedelta(days=2),
            ticket_price="125.50", seats_available=2,
        )
        self.url = f"/api/events/{self.event.pk}/holds"
        self.client.force_authenticate(self.owner)

    def hold(self, tickets=2):
        response = self.client.post(self.url, {"tickets": tickets}, format="json")
        self.assertEqual(response.status_code, 201)
        return response.data

    def action(self, hold, action="confirm"):
        return self.client.post(f"{self.url}/{hold['id']}/{action}", {}, format="json")

    def available(self):
        self.event.refresh_from_db()
        return EventSerializer(self.event).data["bookable_seats"]


class HoldTests(HoldFixture, APITestCase):
    def test_held_seats_block_other_holds_and_direct_booking(self):
        self.hold()
        self.assertEqual(self.available(), 0)
        self.client.force_authenticate(self.other)
        for url in [self.url, f"/api/events/{self.event.pk}/book"]:
            self.assertEqual(self.client.post(url, {"tickets": 1}, format="json").status_code, 400)
        self.assertFalse(Booking.objects.exists())

    def test_release_is_idempotent(self):
        hold = self.hold()
        for _ in range(2):
            self.assertEqual(self.action(hold, "release").status_code, 204)
        self.assertEqual(self.available(), 2)
        self.assertEqual(self.action(hold).status_code, 404)

    def test_repeated_hold_keeps_deadline(self):
        first = self.hold()
        second = self.hold()
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(first["expires_at"], second["expires_at"])
        self.assertTrue(298 <= second["seconds_left"] <= 300)
        self.assertEqual(self.client.post(self.url, {"tickets": 1}, format="json").status_code, 400)

    def test_expiry_returns_seats_without_a_worker(self):
        hold = self.hold()
        from .models import SeatHold
        SeatHold.objects.filter(pk=hold["id"]).update(expires_at=timezone.now())
        self.assertEqual(self.available(), 2)
        self.assertEqual(self.action(hold).status_code, 400)
        self.client.force_authenticate(self.other)
        self.hold()

    def test_other_user_cannot_confirm_or_release(self):
        hold = self.hold()
        self.client.force_authenticate(self.other)
        self.assertEqual(self.action(hold).status_code, 404)
        self.action(hold, "release")
        self.assertEqual(self.available(), 0)
        self.assertFalse(Booking.objects.exists())

    def test_confirmation_retries_and_partial_cancellation(self):
        hold = self.hold()
        first = self.action(hold)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.data["total_price"], "251.00")
        self.assertEqual(self.action(hold).data["id"], first.data["id"])
        self.assertEqual(Booking.objects.count(), 1)
        self.action(hold, "release")
        self.assertEqual(self.available(), 0)
        self.client.post(f"/api/bookings/{first.data['id']}/cancel", {"tickets": 1}, format="json")
        self.assertEqual(self.available(), 1)

    def test_rejects_invalid_quantities_and_anonymous_users(self):
        for count in [0, -1, 1.5, 3]:
            self.assertEqual(self.client.post(self.url, {"tickets": count}, format="json").status_code, 400)
        self.client = APIClient()
        self.assertIn(self.client.post(self.url, {"tickets": 1}, format="json").status_code, [401, 403])

    def test_admin_edit_cannot_overwrite_pending_hold(self):
        from rest_framework.exceptions import ValidationError
        hold = self.hold()
        editor = EventSerializer(self.event, data={"seats_available": 0}, partial=True)
        editor.is_valid(raise_exception=True)
        with self.assertRaises(ValidationError):
            editor.save()
        self.assertEqual(self.action(hold).status_code, 201)

    def test_never_holds_past_start(self):
        self.event.date_time = timezone.now() + timedelta(seconds=40)
        self.event.save()
        self.assertLessEqual(self.hold()["seconds_left"], 40)

    def test_price_change_requires_new_confirmation(self):
        hold = self.hold()
        Event.objects.filter(pk=self.event.pk).update(ticket_price=400)
        self.assertEqual(self.action(hold).status_code, 400)
        self.assertFalse(Booking.objects.exists())


@skipUnless(connection.vendor == "postgresql", "Requires PostgreSQL row locks")
class ConcurrentHoldTests(HoldFixture, TransactionTestCase):
    client_class = APIClient

    def test_only_one_buyer_can_hold_the_last_seat(self):
        Event.objects.filter(pk=self.event.pk).update(seats_available=1)
        gate = Barrier(2, timeout=10)

        def attempt(user):
            client = APIClient()
            client.force_authenticate(user)
            try:
                gate.wait()
                return client.post(self.url, {"tickets": 1}, format="json").status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt, [self.owner, self.other]))
        self.assertEqual(sorted(results), [201, 400])
