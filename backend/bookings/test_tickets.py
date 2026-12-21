from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest import skipUnless

from django.db import connection, connections
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from .models import Booking
from .test_holds import HoldFixture


class PassFixture(HoldFixture):
    def setUp(self):
        super().setUp()
        self.other.is_staff = True
        self.other.save()
        self.staff = APIClient()
        self.staff.force_authenticate(self.other)
        self.booking = Booking.objects.create(user=self.owner, event=self.event,
                                              tickets=2, total_price="210.00")
        self.url = f"/api/bookings/{self.booking.pk}"
        self.path = self.url + "/tickets"

    def tickets(self):
        response = self.client.post(self.path)
        self.assertEqual(response.status_code, 200)
        return response.data

    def scan(self, token, code="HOLD1"):
        return self.staff.post("/api/tickets/check-in", {"token": token, "event_code": code}, format="json")

    def cancel(self, count):
        return self.client.post(self.url + "/cancel", {"tickets": count}, format="json")


class TicketTests(PassFixture, APITestCase):
    def test_unique_and_stable_for_existing_booking(self):
        first = self.tickets()
        self.assertEqual(len(first), 2)
        self.assertNotEqual(first[0]["token"], first[1]["token"])
        self.assertEqual(first, self.tickets())
        self.assertTrue(first[0]["qr"].startswith("data:image/png;base64,"))

    def test_owner_only_pdf(self):
        url = self.path + "/1.pdf"
        self.tickets()
        response = self.client.get(url)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(self.staff.get(url).status_code, 404)
        self.assertEqual(self.staff.post(self.path).status_code, 404)

    def test_staff_only(self):
        token = self.tickets()[0]["token"]
        result = self.client.post("/api/tickets/check-in", {"token":token,"event_code":"HOLD1"}, format="json")
        self.assertEqual(result.status_code, 403)
        self.assertEqual(self.scan(token).status_code, 200)

    def test_wrong_event_and_invalid_token(self):
        token = self.tickets()[0]["token"]
        self.assertEqual(self.scan(token, "OTHER").status_code, 404)
        self.assertEqual(self.scan("unknown").status_code, 400)
        self.assertEqual(self.scan(token).status_code, 200)

    def test_partial_cancel_invalidates_highest_number(self):
        a, b = self.tickets()
        self.assertEqual(self.cancel(1).status_code, 200)
        self.assertEqual(self.scan(b["token"]).status_code, 409)
        self.assertEqual(self.client.get(self.path + "/2.pdf").status_code, 404)
        self.assertEqual(self.scan(a["token"]).status_code, 200)

    def test_previously_cancelled_booking(self):
        self.cancel(1)
        self.assertEqual(len(self.tickets()), 1)
        self.cancel(1)
        self.assertEqual(self.client.post(self.path).status_code, 400)

    def test_used_ticket_cannot_be_cancelled_or_scanned_again(self):
        a, b = self.tickets()
        self.assertEqual(self.scan(b["token"]).status_code, 200)
        self.assertEqual(self.scan(b["token"]).status_code, 409)
        self.assertEqual(self.cancel(2).status_code, 400)
        self.assertEqual(self.cancel(1).status_code, 200)
        self.assertEqual(self.scan(a["token"]).status_code, 409)
        self.assertEqual(self.client.get(self.path + "/2.pdf").status_code, 404)
        self.event.refresh_from_db()
        self.assertEqual(self.event.seats_available, 3)

    def test_past_day_rejected(self):
        token = self.tickets()[0]["token"]
        self.event.date_time = timezone.now() - timedelta(days=2)
        self.event.save()
        self.assertEqual(self.scan(token).status_code, 409)


@skipUnless(connection.vendor == "postgresql", "Requires row locking")
class ConcurrentScanTests(PassFixture, TransactionTestCase):
    client_class = APIClient

    def test_simultaneous_scans_admit_once(self):
        token = self.tickets()[0]["token"]
        gate = Barrier(2, timeout=15)
        def attempt(_):
            staff = APIClient()
            staff.force_authenticate(self.other)
            try:
                gate.wait()
                return staff.post("/api/tickets/check-in", {
                    "token": token, "event_code": "HOLD1"
                }, format="json").status_code
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(attempt, range(2))), [200, 409])
