from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from events.models import Event
from . import models


User = get_user_model()


class TicketBookingTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="sahil",
            password="SecurePass@123",
        )

        self.event = Event.objects.create(
            event_code="EVT001",
            name="Delhi Music Festival",
            venue="Delhi Stadium",
            category="Concert",
            date_time=timezone.now() + timedelta(days=10),
            ticket_price=Decimal("999.00"),
            seats_available=100,
        )

        self.url = f"/api/events/{self.event.id}/book"

        self.client.force_authenticate(user=self.user)

    def book_tickets(self, tickets):
        return self.client.post(
            self.url,
            {"tickets": tickets},
            format="json",
        )

    def assert_booking_rejected(self, tickets):
        initial_seats = self.event.seats_available

        response = self.book_tickets(tickets)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.event.refresh_from_db()

        self.assertEqual(
            self.event.seats_available,
            initial_seats,
        )

        self.assertEqual(models.Booking.objects.count(), 0)
        self.assertTrue(response.data)

    def test_user_can_book_tickets(self):
        response = self.book_tickets(2)

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(models.Booking.objects.count(), 1)

        booking = models.Booking.objects.get()

        self.assertEqual(booking.user, self.user)
        self.assertEqual(booking.event, self.event)
        self.assertEqual(booking.tickets, 2)
        self.assertEqual(booking.status, "confirmed")
        self.assertIsNotNone(booking.booked_at)

    def test_booking_reduces_available_seats(self):
        response = self.book_tickets(5)

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.event.refresh_from_db()

        self.assertEqual(self.event.seats_available, 95)

    def test_booking_calculates_total_price(self):
        response = self.book_tickets(3)

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        booking = models.Booking.objects.get()

        self.assertEqual(
            booking.total_price,
            Decimal("2997.00"),
        )

    def test_booking_preserves_original_price(self):
        response = self.book_tickets(2)

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.event.ticket_price = Decimal("1500.00")
        self.event.save()

        booking = models.Booking.objects.get()

        self.assertEqual(
            booking.total_price,
            Decimal("1998.00"),
        )

    def test_zero_tickets_are_rejected(self):
        self.assert_booking_rejected(0)

    def test_negative_tickets_are_rejected(self):
        self.assert_booking_rejected(-3)

    def test_fractional_tickets_are_rejected(self):
        self.assert_booking_rejected(2.5)

    def test_non_numeric_tickets_are_rejected(self):
        self.assert_booking_rejected("abc")

    def test_booking_more_than_available_seats_is_rejected(self):
        self.assert_booking_rejected(101)

    def test_sold_out_event_cannot_be_booked(self):
        self.event.seats_available = 0
        self.event.save()

        self.assert_booking_rejected(1)

    def test_past_event_cannot_be_booked(self):
        self.event.date_time = (
            timezone.now() - timedelta(days=1)
        )

        self.event.save()

        self.assert_booking_rejected(2)

    def test_user_can_book_all_remaining_seats(self):
        response = self.book_tickets(100)

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.event.refresh_from_db()

        self.assertEqual(self.event.seats_available, 0)

    def test_unauthenticated_user_cannot_book(self):
        self.client.force_authenticate(user=None)

        response = self.book_tickets(2)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.event.refresh_from_db()

        self.assertEqual(self.event.seats_available, 100)

    def test_missing_ticket_count_is_rejected(self):
        response = self.client.post(
            self.url,
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.event.refresh_from_db()

        self.assertEqual(self.event.seats_available, 100)
        self.assertEqual(models.Booking.objects.count(), 0)

    def test_multiple_bookings_reduce_seats_correctly(self):
        first_response = self.book_tickets(10)
        second_response = self.book_tickets(15)

        self.assertEqual(
            first_response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_201_CREATED,
        )

        self.event.refresh_from_db()

        self.assertEqual(self.event.seats_available, 75)
        self.assertEqual(models.Booking.objects.count(), 2)
        
class BookingManagementTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="sahil",
            password="SecurePass@123",
        )

        self.other_user = User.objects.create_user(
            username="rahul",
            password="SecurePass@123",
        )

        self.event = Event.objects.create(
            event_code="EVT001",
            name="Delhi Music Festival",
            venue="Delhi Stadium",
            category="Concert",
            date_time=timezone.now() + timedelta(days=10),
            ticket_price=Decimal("999.00"),
            seats_available=98,
        )

        self.booking = models.Booking.objects.create(
            user=self.user,
            event=self.event,
            tickets=2,
            total_price=Decimal("1998.00"),
        )

        self.bookings_url = "/api/bookings/me"

        self.cancel_url = (
            f"/api/bookings/{self.booking.id}/cancel"
        )

        self.client.force_authenticate(user=self.user)

    def test_user_can_view_own_bookings(self):
        response = self.client.get(self.bookings_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], self.booking.id)
        self.assertEqual(response.data[0]["tickets"], 2)
        self.assertEqual(response.data[0]["status"], "confirmed")

    def test_user_cannot_view_other_users_bookings(self):
        self.client.force_authenticate(user=self.other_user)

        response = self.client.get(self.bookings_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(response.data, [])

    def test_unauthenticated_user_cannot_view_bookings(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(self.bookings_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_owner_can_cancel_booking(self):
        response = self.client.post(self.cancel_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.booking.refresh_from_db()

        self.assertEqual(self.booking.status, "cancelled")

    def test_cancellation_restores_available_seats(self):
        response = self.client.post(self.cancel_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.event.refresh_from_db()

        self.assertEqual(self.event.seats_available, 100)

    def test_other_user_cannot_cancel_booking(self):
        self.client.force_authenticate(user=self.other_user)

        response = self.client.post(self.cancel_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.booking.refresh_from_db()
        self.event.refresh_from_db()

        self.assertEqual(self.booking.status, "confirmed")
        self.assertEqual(self.event.seats_available, 98)

    def test_booking_cannot_be_cancelled_twice(self):
        first_response = self.client.post(self.cancel_url)

        self.assertEqual(
            first_response.status_code,
            status.HTTP_200_OK,
        )

        second_response = self.client.post(self.cancel_url)

        self.assertEqual(
            second_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.event.refresh_from_db()
        self.booking.refresh_from_db()

        self.assertEqual(self.event.seats_available, 100)
        self.assertEqual(self.booking.status, "cancelled")

    def test_past_event_booking_cannot_be_cancelled(self):
        self.event.date_time = (
            timezone.now() - timedelta(days=1)
        )

        self.event.save()

        response = self.client.post(self.cancel_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.booking.refresh_from_db()
        self.event.refresh_from_db()

        self.assertEqual(self.booking.status, "confirmed")
        self.assertEqual(self.event.seats_available, 98)

    def test_unauthenticated_user_cannot_cancel_booking(self):
        self.client.force_authenticate(user=None)

        response = self.client.post(self.cancel_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.booking.refresh_from_db()

        self.assertEqual(self.booking.status, "confirmed")

    def test_cancelled_booking_remains_in_history(self):
        cancel_response = self.client.post(self.cancel_url)

        self.assertEqual(
            cancel_response.status_code,
            status.HTTP_200_OK,
        )

        response = self.client.get(self.bookings_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(len(response.data), 1)

        self.assertEqual(
            response.data[0]["status"],
            "cancelled",
        )

    def test_cancellation_preserves_booking_price(self):
        response = self.client.post(self.cancel_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.booking.refresh_from_db()

        self.assertEqual(
            self.booking.total_price,
            Decimal("1998.00"),
        )

        self.assertEqual(self.booking.tickets, 2)
        
