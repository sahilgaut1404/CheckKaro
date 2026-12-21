import hmac
from unittest.mock import Mock, patch

import requests
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import Booking, SeatHold
from .test_holds import HoldFixture


@override_settings(RAZORPAY_TEST_MODE=True, RAZORPAY_KEY_ID="rzp_test_example",
                   RAZORPAY_KEY_SECRET="unit-test-secret")
class PaymentTests(HoldFixture, APITestCase):
    def setUp(self):
        super().setUp()
        self.payment = {
            "id": "pay_demo", "order_id": "order_demo", "currency": "INR",
            "amount": 25100, "status": "captured", "captured": True, "amount_refunded": 0,
        }
        self.order = {"id": "order_demo", "amount": 25100, "currency": "INR"}
        post = patch("requests.post", return_value=Mock(status_code=200, json=lambda: self.order))
        get = patch("requests.get", return_value=Mock(status_code=200, json=lambda: self.payment))
        self.create = post.start()
        self.fetch = get.start()
        self.addCleanup(post.stop)
        self.addCleanup(get.stop)
        self.held = self.hold()
        self.base = self.url + "/" + self.held["id"]
        self.callback = {
            "razorpay_order_id": "order_demo",
            "razorpay_payment_id": "pay_demo",
            "razorpay_signature": hmac.digest(b"unit-test-secret", b"order_demo|pay_demo", "sha256").hex(),
        }

    def order_request(self):
        return self.client.post(self.base + "/order", {"amount": 1}, format="json")

    def verify(self):
        return self.client.post(self.base + "/verify", self.callback, format="json")

    def test_amount_comes_from_hold_and_order_retries_are_safe(self):
        self.assertTrue(self.held["payment_required"])
        self.assertEqual(self.order_request().status_code, 200)
        response = self.order_request()
        self.assertEqual(response.data["order_id"], "order_demo")
        self.assertNotIn("unit-test-secret", str(response.data))
        self.create.assert_called_once()
        self.assertEqual(self.create.call_args.kwargs["json"]["amount"], 25100)
        self.assertFalse(Booking.objects.exists())

    def test_old_endpoints_cannot_skip_payment(self):
        self.assertEqual(self.action(self.held).status_code, 400)
        self.action(self.held, "release")
        url = f"/api/events/{self.event.pk}/book"
        self.assertEqual(self.client.post(url, {"tickets": 1}, format="json").status_code, 400)
        self.assertFalse(Booking.objects.exists())

    def test_valid_callback_books_once(self):
        self.order_request()
        first = self.verify()
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.data["id"], self.verify().data["id"])
        self.assertEqual(Booking.objects.count(), 1)
        self.assertEqual(self.available(), 0)
        self.assertEqual(SeatHold.objects.get(pk=self.held["id"]).payment_id, "pay_demo")

    def test_wrong_signature_or_order_rejected_before_fetch(self):
        self.order_request()
        original = self.callback.copy()
        for key in original:
            self.callback = {**original, key: "incorrect"}
            self.assertEqual(self.verify().status_code, 400)
        self.fetch.assert_not_called()
        self.assertFalse(Booking.objects.exists())

    def test_payment_must_be_captured_for_exact_order_and_amount(self):
        self.order_request()
        for field, value in (("currency", "USD"), ("amount", 12), ("status", "authorized"),
                             ("captured", False), ("order_id", "order_other"), ("id", "pay_other"),
                             ("amount_refunded", 1)):
            with self.subTest(field=field), patch.dict(self.payment, {field: value}):
                self.assertEqual(self.verify().status_code, 400)
        self.assertFalse(Booking.objects.exists())

    def test_other_user_cannot_pay_or_verify(self):
        self.order_request()
        self.client.force_authenticate(self.other)
        self.assertEqual(self.order_request().status_code, 404)
        self.assertEqual(self.verify().status_code, 404)
        self.fetch.assert_not_called()

    def test_expired_hold_rejects_late_payment(self):
        self.order_request()
        SeatHold.objects.filter(pk=self.held["id"]).update(expires_at=timezone.now())
        self.assertEqual(self.verify().status_code, 400)
        self.assertEqual(self.available(), 2)
        self.assertFalse(Booking.objects.exists())

    def test_release_blocks_late_callback(self):
        self.order_request()
        self.action(self.held, "release")
        self.assertIn(self.verify().status_code, [400, 404])
        self.assertFalse(Booking.objects.exists())

    def test_gateway_timeout_allows_retry(self):
        self.order_request()
        self.fetch.side_effect = requests.Timeout()
        self.assertEqual(self.verify().status_code, 503)
        self.assertFalse(Booking.objects.exists())
        self.fetch.side_effect = None
        self.assertEqual(self.verify().status_code, 201)

    @override_settings(RAZORPAY_KEY_ID="rzp_live_example")
    def test_rejects_live_keys(self):
        self.assertEqual(self.order_request().status_code, 503)
        self.create.assert_not_called()

    def test_free_tickets_skip_checkout(self):
        self.action(self.held, "release")
        self.event.ticket_price = 0
        self.event.save()
        free = self.hold()
        self.assertFalse(free["payment_required"])
        self.assertEqual(self.action(free).status_code, 201)
        self.create.assert_not_called()

    def test_hold_expiring_during_capture_check_never_books(self):
        self.order_request()

        def slow_response(*args, **kwargs):
            SeatHold.objects.filter(pk=self.held["id"]).update(expires_at=timezone.now())
            return Mock(status_code=200, json=lambda: self.payment)

        self.fetch.side_effect = slow_response
        self.assertEqual(self.verify().status_code, 400)
        self.assertFalse(Booking.objects.exists())
        self.assertEqual(self.available(), 2)

    def test_failed_order_can_be_retried(self):
        self.create.side_effect = requests.Timeout()
        self.assertEqual(self.order_request().status_code, 503)
        self.create.side_effect = None
        self.assertEqual(self.order_request().status_code, 200)
        self.assertFalse(Booking.objects.exists())

    def test_forged_signature_for_correct_order_is_rejected(self):
        self.order_request()
        self.callback["razorpay_signature"] = "0" * 64
        self.assertEqual(self.verify().status_code, 400)
        self.fetch.assert_not_called()
        self.assertFalse(Booking.objects.exists())
