from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from . import models


class EventModelTests(TestCase):

    def setUp(self):
        self.event_data = {
            "event_code": "EVT001",
            "name": "Delhi Music Festival",
            "venue": "Jawaharlal Nehru Stadium",
            "category": "Concert",
            "date_time": timezone.now() + timedelta(days=10),
            "ticket_price": Decimal("999.00"),
            "seats_available": 100,
        }

    def test_event_can_be_created(self):
        event = models.Event.objects.create(**self.event_data)

        self.assertIsNotNone(event.id)
        self.assertEqual(event.event_code, "EVT001")
        self.assertEqual(event.name, "Delhi Music Festival")
        self.assertEqual(event.venue, "Jawaharlal Nehru Stadium")
        self.assertEqual(event.category, "Concert")
        self.assertEqual(event.date_time, self.event_data["date_time"])
        self.assertEqual(event.ticket_price, Decimal("999.00"))
        self.assertEqual(event.seats_available, 100)

    def test_duplicate_event_code_is_rejected(self):
        models.Event.objects.create(**self.event_data)

        duplicate = models.Event(**self.event_data)

        with self.assertRaises(ValidationError) as error:
            duplicate.full_clean()

        self.assertIn("event_code", error.exception.message_dict)

    def test_database_enforces_unique_event_code(self):
        models.Event.objects.create(**self.event_data)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                models.Event.objects.create(**self.event_data)

        self.assertEqual(models.Event.objects.count(), 1)

    def test_duplicate_event_code_on_update_is_rejected(self):
        models.Event.objects.create(**self.event_data)

        data = self.event_data.copy()
        data["event_code"] = "EVT002"

        event = models.Event.objects.create(**data)
        event.event_code = "EVT001"

        with self.assertRaises(ValidationError) as error:
            event.full_clean()

        self.assertIn("event_code", error.exception.message_dict)

    def test_negative_ticket_price_is_rejected(self):
        data = self.event_data.copy()
        data["ticket_price"] = Decimal("-100.00")

        event = models.Event(**data)

        with self.assertRaises(ValidationError) as error:
            event.full_clean()

        self.assertIn("ticket_price", error.exception.message_dict)

    def test_negative_seats_are_rejected(self):
        data = self.event_data.copy()
        data["seats_available"] = -10

        event = models.Event(**data)

        with self.assertRaises(ValidationError) as error:
            event.full_clean()

        self.assertIn("seats_available", error.exception.message_dict)

    def test_zero_available_seats_are_allowed(self):
        data = self.event_data.copy()
        data["seats_available"] = 0

        event = models.Event(**data)
        event.full_clean()
        event.save()

        self.assertEqual(event.seats_available, 0)

    def test_free_event_is_allowed(self):
        data = self.event_data.copy()
        data["ticket_price"] = Decimal("0.00")

        event = models.Event(**data)
        event.full_clean()
        event.save()

        self.assertEqual(event.ticket_price, Decimal("0.00"))
        
User = get_user_model()


class EventAPITests(APITestCase):

    def setUp(self):
        self.url = "/api/events"

        self.admin = User.objects.create_user(
            username="admin",
            password="AdminPass@123",
            is_staff=True,
        )

        self.user = User.objects.create_user(
            username="sahil",
            password="SecurePass@123",
        )

        self.event_data = {
            "event_code": "EVT001",
            "name": "Delhi Music Festival",
            "venue": "Jawaharlal Nehru Stadium",
            "category": "Concert",
            "date_time": (
                timezone.now() + timedelta(days=10)
            ).isoformat(),
            "ticket_price": "999.00",
            "seats_available": 100,
        }

    def create_event(self):
        return models.Event.objects.create(**self.event_data)

    def test_admin_can_create_event(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            self.url,
            self.event_data,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(models.Event.objects.count(), 1)
        self.assertEqual(response.data["event_code"], "EVT001")

    def test_regular_user_cannot_create_event(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            self.url,
            self.event_data,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertEqual(models.Event.objects.count(), 0)

    def test_authenticated_user_can_view_events(self):
        self.create_event()

        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["event_code"], "EVT001")

    def test_unauthenticated_user_cannot_view_events(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_only_upcoming_events_are_displayed(self):
        self.create_event()

        past_event = self.event_data.copy()
        past_event["event_code"] = "EVT002"
        past_event["date_time"] = (
            timezone.now() - timedelta(days=2)
        )

        models.Event.objects.create(**past_event)

        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["event_code"], "EVT001")

    def test_admin_can_update_event(self):
        event = self.create_event()

        self.client.force_authenticate(user=self.admin)

        data = self.event_data.copy()
        data["name"] = "Mumbai Music Festival"

        response = self.client.put(
            f"{self.url}/{event.id}",
            data,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        event.refresh_from_db()

        self.assertEqual(event.name, "Mumbai Music Festival")

    def test_regular_user_cannot_update_event(self):
        event = self.create_event()

        self.client.force_authenticate(user=self.user)

        data = self.event_data.copy()
        data["name"] = "Unauthorized Update"

        response = self.client.put(
            f"{self.url}/{event.id}",
            data,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        event.refresh_from_db()

        self.assertEqual(event.name, "Delhi Music Festival")

    def test_admin_can_delete_event(self):
        event = self.create_event()

        self.client.force_authenticate(user=self.admin)

        response = self.client.delete(
            f"{self.url}/{event.id}"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertEqual(models.Event.objects.count(), 0)

    def test_regular_user_cannot_delete_event(self):
        event = self.create_event()

        self.client.force_authenticate(user=self.user)

        response = self.client.delete(
            f"{self.url}/{event.id}"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertTrue(
            models.Event.objects.filter(id=event.id).exists()
        )

    def test_duplicate_event_code_is_rejected_on_creation(self):
        self.create_event()

        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            self.url,
            self.event_data,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("event_code", response.data)
        self.assertEqual(models.Event.objects.count(), 1)

    def test_duplicate_event_code_is_rejected_on_update(self):
        self.create_event()

        data = self.event_data.copy()
        data["event_code"] = "EVT002"

        event = models.Event.objects.create(**data)

        self.client.force_authenticate(user=self.admin)

        response = self.client.put(
            f"{self.url}/{event.id}",
            self.event_data,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("event_code", response.data)

        event.refresh_from_db()

        self.assertEqual(event.event_code, "EVT002")

class EventSearchTests(APITestCase):

    def setUp(self):
        self.url = "/api/events/search"

        self.user = User.objects.create_user(
            username="sahil",
            password="SecurePass@123",
        )

        self.client.force_authenticate(user=self.user)

        self.now = timezone.now()

        self.create_event(
            "EVT001",
            "Delhi Music Festival",
            "Delhi Stadium",
            "Concert",
            5,
            "999.00",
        )

        self.create_event(
            "EVT002",
            "Tech Conference",
            "Mumbai Convention Centre",
            "Conference",
            15,
            "1500.00",
        )

        self.create_event(
            "EVT003",
            "Cricket Championship",
            "Delhi Stadium",
            "Sports",
            25,
            "500.00",
        )

        self.create_event(
            "EVT004",
            "Past Music Festival",
            "Delhi Stadium",
            "Concert",
            -5,
            "800.00",
        )

    def create_event(
        self, code, name, venue, category, days, price
    ):
        return models.Event.objects.create(
            event_code=code,
            name=name,
            venue=venue,
            category=category,
            date_time=self.now + timedelta(days=days),
            ticket_price=Decimal(price),
            seats_available=100,
        )

    def test_search_by_event_name(self):
        response = self.client.get(
            self.url, {"name": "music"}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["event_code"], "EVT001")

    def test_search_by_venue(self):
        response = self.client.get(
            self.url, {"venue": "delhi"}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

        codes = {event["event_code"] for event in response.data}
        self.assertEqual(codes, {"EVT001", "EVT003"})

    def test_search_by_category(self):
        response = self.client.get(
            self.url, {"category": "sports"}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["event_code"], "EVT003")

    def test_filter_by_date_range(self):
        start_date = timezone.localdate(
            self.now + timedelta(days=10)
        )

        end_date = timezone.localdate(
            self.now + timedelta(days=20)
        )

        response = self.client.get(
            self.url,
            {
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["event_code"], "EVT002")

    def test_filter_by_price_range(self):
        response = self.client.get(
            self.url,
            {
                "min_price": "500",
                "max_price": "1000",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

        codes = {event["event_code"] for event in response.data}
        self.assertEqual(codes, {"EVT001", "EVT003"})

    def test_multiple_filters_together(self):
        response = self.client.get(
            self.url,
            {
                "venue": "Delhi",
                "category": "Concert",
                "max_price": "1000",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["event_code"], "EVT001")

    def test_search_excludes_past_events(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 3)

        codes = [event["event_code"] for event in response.data]

        self.assertNotIn("EVT004", codes)

    def test_search_with_no_matching_events(self):
        response = self.client.get(
            self.url, {"name": "Unknown Festival"}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_unauthenticated_user_cannot_search(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_invalid_price_is_rejected(self):
        response = self.client.get(
            self.url, {"min_price": "invalid"}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_invalid_date_is_rejected(self):
        response = self.client.get(
            self.url, {"start_date": "invalid-date"}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
class AddSeatsTests(APITestCase):

    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin",
            password="AdminPass@123",
            is_staff=True,
        )

        self.user = User.objects.create_user(
            username="sahil",
            password="SecurePass@123",
        )

        self.event = models.Event.objects.create(
            event_code="EVT001",
            name="Delhi Music Festival",
            venue="Delhi Stadium",
            category="Concert",
            date_time=timezone.now() + timedelta(days=10),
            ticket_price=Decimal("999.00"),
            seats_available=100,
        )

        self.url = f"/api/events/{self.event.id}/add-seats"

        self.client.force_authenticate(user=self.admin)

    def add_seats(self, seats):
        return self.client.post(
            self.url,
            {"seats": seats},
            format="json",
        )

    def assert_seats_rejected(self, seats):
        initial_seats = self.event.seats_available

        response = self.add_seats(seats)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.event.refresh_from_db()

        self.assertEqual(
            self.event.seats_available,
            initial_seats,
        )

    def test_admin_can_add_seats(self):
        response = self.add_seats(50)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.event.refresh_from_db()

        self.assertEqual(self.event.seats_available, 150)

    def test_regular_user_cannot_add_seats(self):
        self.client.force_authenticate(user=self.user)

        response = self.add_seats(50)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.event.refresh_from_db()

        self.assertEqual(self.event.seats_available, 100)

    def test_unauthenticated_user_cannot_add_seats(self):
        self.client.force_authenticate(user=None)

        response = self.add_seats(50)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.event.refresh_from_db()

        self.assertEqual(self.event.seats_available, 100)

    def test_negative_seats_are_rejected(self):
        self.assert_seats_rejected(-10)

    def test_zero_seats_are_rejected(self):
        self.assert_seats_rejected(0)

    def test_fractional_seats_are_rejected(self):
        self.assert_seats_rejected(2.5)

    def test_non_numeric_seats_are_rejected(self):
        self.assert_seats_rejected("abc")

    def test_missing_seats_are_rejected(self):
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

    def test_admin_can_add_seats_to_sold_out_event(self):
        self.event.seats_available = 0
        self.event.save()

        response = self.add_seats(25)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.event.refresh_from_db()

        self.assertEqual(self.event.seats_available, 25)

    def test_multiple_seat_additions_are_calculated_correctly(self):
        first_response = self.add_seats(20)
        second_response = self.add_seats(30)

        self.assertEqual(
            first_response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_200_OK,
        )

        self.event.refresh_from_db()

        self.assertEqual(self.event.seats_available, 150)