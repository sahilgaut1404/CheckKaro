from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from events.models import Event
from .models import Booking


class PartialCancellationTests(APITestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username="owner")
        self.client.force_authenticate(user=self.owner)
        self.event = Event.objects.create(
            event_code="PARTIAL", name="Delhi Live", venue="Delhi",
            category="Concert", date_time=timezone.now() + timedelta(days=2),
            ticket_price=Decimal("1000.00"), seats_available=95,
        )
        self.booking = Booking.objects.create(
            user=self.owner, event=self.event, tickets=5, total_price=Decimal("4995.00")
        )
        self.url = f"/api/bookings/{self.booking.pk}/cancel"

    def cancel(self, tickets, **extra):
        return self.client.post(self.url, {"tickets": tickets, **extra}, format="json")

    def check_state(self, cancelled):
        self.booking.refresh_from_db()
        self.event.refresh_from_db()
        self.assertEqual(self.event.seats_available, 95 + cancelled)
        self.assertEqual(self.booking.tickets, 5)
        self.assertEqual(self.booking.total_price, Decimal("4995.00"))
        self.assertEqual(self.booking.status, "cancelled" if cancelled == 5 else "confirmed")
        self.assertEqual(self.booking.cancelled_tickets, cancelled)

    def test_partial_cancellation_keeps_remaining_tickets(self):
        result = self.cancel(2)
        self.assertEqual(result.status_code, 200)
        self.check_state(2)
        history = self.client.get("/api/bookings/me").data[0]
        self.assertEqual(history["remaining_tickets"], 3)
        self.assertEqual(history["remaining_total"], "2997.00")

    def test_cancelling_last_ticket_closes_booking_once(self):
        self.assertEqual(self.cancel(4).status_code, 200)
        self.assertEqual(self.cancel(1).status_code, 200)
        self.assertEqual(self.cancel(1).status_code, 400)
        self.check_state(5)

    def test_cannot_release_more_than_remaining(self):
        self.cancel(3)
        self.assertEqual(self.cancel(3).status_code, 400)
        self.check_state(3)

    def test_repeated_request_from_stale_dialog_is_rejected(self):
        self.assertEqual(self.cancel(1, expected_remaining=5).status_code, 200)
        self.assertEqual(self.cancel(1, expected_remaining=5).status_code, 400)
        self.check_state(1)

    def test_invalid_quantities_preserve_all_seats(self):
        for value in (0, -1, 1.5, "abc", None, True, 6):
            with self.subTest(value=value):
                self.assertEqual(self.cancel(value).status_code, 400)
        self.check_state(0)

    def test_unrecognized_input_does_not_cancel_everything(self):
        response = self.client.post(self.url, {"seats": 2}, format="json")
        self.assertEqual(response.status_code, 400)
        self.check_state(0)

    def test_original_empty_request_cancels_only_remaining_tickets(self):
        self.cancel(2)
        self.assertEqual(self.client.post(self.url).status_code, 200)
        self.check_state(5)

    def test_another_user_cannot_release_seats(self):
        self.client.force_authenticate(user=get_user_model().objects.create_user(username="other"))
        self.assertEqual(self.cancel(1).status_code, 403)
        self.check_state(0)

    def test_started_event_cannot_be_partially_cancelled(self):
        self.event.date_time = timezone.now() - timedelta(minutes=1)
        self.event.save()
        self.assertEqual(self.cancel(1).status_code, 400)
        self.check_state(0)
