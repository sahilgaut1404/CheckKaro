"""Test-only Razorpay Standard Checkout. All prices come from the locked hold."""
import hmac
import re

import requests
from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.urls import path
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from events.models import Event
from .models import SeatHold
from .serializers import BookingSerializer
from .services import confirm_reservation

BASE = "https://api.razorpay.com/v1"


class GatewayUnavailable(APIException):
    status_code = 503
    default_detail = "Razorpay Test Mode is unavailable. Please retry."


def reject(message):
    raise ValidationError({"detail": message})


def credentials():
    key = getattr(settings, "RAZORPAY_KEY_ID", "") or ""
    secret = getattr(settings, "RAZORPAY_KEY_SECRET", "")
    if not getattr(settings, "RAZORPAY_TEST_MODE", False) or not key.startswith("rzp_test_") or not secret:
        raise GatewayUnavailable("Check the Razorpay test credentials on the server.")
    return key, secret


def gateway(request_method, endpoint, **options):
    try:
        response = request_method(BASE + endpoint, auth=credentials(), timeout=(3, 8),
                                  allow_redirects=False, **options)
        if response.status_code not in (200, 201):
            raise GatewayUnavailable()
        data = response.json()
        if not isinstance(data, dict):
            raise GatewayUnavailable()
        return data
    except (requests.RequestException, ValueError):
        raise GatewayUnavailable() from None


def active(hold):
    if hold.expires_at <= timezone.now() or hold.event.date_time <= timezone.now():
        reject("The hold expired. No tickets were issued.")
    if hold.event.ticket_price != hold.unit_price:
        reject("The ticket price changed. Please start again.")
    if hold.unit_price <= 0:
        reject("Free tickets use regular confirmation.")


def paise(hold):
    return int(hold.unit_price * hold.tickets * 100)


class CreateOrder(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk, hold_id):
        # Only lock this hold during order creation, so retries share a single order.
        hold = get_object_or_404(SeatHold.objects.select_for_update(), pk=hold_id,
                                 event_id=pk, user=request.user)
        if hold.booking_id:
            reject("Already booked. Check My bookings.")
        active(hold)
        key, _ = credentials()
        amount = paise(hold)
        if amount < 100:
            reject("Razorpay requires a minimum order of ₹1.")
        if not hold.order_id:
            order = gateway(requests.post, "/orders", json={
                "amount": amount, "currency": "INR", "receipt": hold.pk.hex,
            })
            if (not re.fullmatch(r"order_[a-zA-Z0-9]+", str(order.get("id")))
                    or order.get("amount") != amount or order.get("currency") != "INR"):
                raise GatewayUnavailable()
            hold.order_id = order["id"]
            hold.save(update_fields=["order_id"])
        active(hold)
        return Response({"key": key, "order_id": hold.order_id, "amount": amount, "currency": "INR"})


class VerifyPayment(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, hold_id):
        hold = get_object_or_404(SeatHold, pk=hold_id, event_id=pk, user=request.user)
        if not isinstance(request.data, dict):
            reject("Invalid checkout response.")
        payment = request.data.get("razorpay_payment_id")
        signature = request.data.get("razorpay_signature")
        if (not hold.order_id or request.data.get("razorpay_order_id") != hold.order_id
                or not isinstance(payment, str) or not re.fullmatch(r"pay_[A-Za-z0-9]{1,60}", payment)
                or not isinstance(signature, str) or not re.fullmatch(r"[a-f0-9]{64}", signature)):
            reject("Invalid checkout response.")
        _, secret = credentials()
        message = f"{hold.order_id}|{payment}".encode()
        expected = hmac.digest(secret.encode(), message, "sha256").hex()
        if not hmac.compare_digest(expected, signature):
            reject("Payment signature could not be verified.")
        if hold.booking_id:
            return self.receipt(hold, payment)
        active(hold)
        result = gateway(requests.get, "/payments/" + payment)
        if (result.get("id") != payment or result.get("order_id") != hold.order_id
                or result.get("amount") != paise(hold) or result.get("currency") != "INR"
                or result.get("status") != "captured" or result.get("captured") is not True
                or result.get("amount_refunded", 0) != 0):
            reject("Payment is pending or does not match the order. Retry verification.")
        # A release, expiry or another callback may have happened during the fetch.
        with transaction.atomic():
            event = get_object_or_404(Event.objects.select_for_update(), pk=pk)
            locked = get_object_or_404(SeatHold.objects.select_for_update(), pk=hold.pk,
                                       user=request.user, event=event, order_id=hold.order_id)
            if locked.booking_id:
                return self.receipt(locked, payment)
            locked.event = event
            active(locked)
            if paise(locked) != result["amount"]:
                reject("The total changed. No tickets were issued.")
            locked.payment_id = payment
            locked.save(update_fields=["payment_id"])
            booking = confirm_reservation(locked)
            return Response(BookingSerializer(booking).data, status=201)

    def receipt(self, hold, payment):
        if hold.payment_id != payment:
            reject("This order already has a different payment.")
        return Response(BookingSerializer(hold.booking).data)


urlpatterns = [
    path("api/events/<int:pk>/holds/<uuid:hold_id>/order", CreateOrder.as_view()),
    path("api/events/<int:pk>/holds/<uuid:hold_id>/verify", VerifyPayment.as_view()),
]
