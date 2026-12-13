from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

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