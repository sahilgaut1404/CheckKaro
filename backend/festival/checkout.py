"""CheckKaro competition checkout. One sandbox order per entry, one pass per member."""

import base64
import hmac
import re
import requests
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.urls import path
from django.utils import timezone
from rest_framework import serializers
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from bookings.payments import credentials, gateway, GatewayUnavailable
from bookings.tickets import qr_bytes
from .models import CompetitionEntry, CompetitionOrder, ParticipantPass, Participation


def reject(message):
    raise serializers.ValidationError({"detail": message})


def paid(entry):
    order = getattr(entry, "checkout", None)
    return bool(
        order
        and order.verified_at
        and order.payment_id
        and order.amount_paise == int(entry.competition.entry_fee * 100)
    )


def eligible(entry):
    if entry.members.count() < entry.competition.min_size:
        reject("Your team needs more members.")
    if entry.competition.entry_fee and not paid(entry):
        reject("Waiting for the leader's payment.")


def leader_entry(request, pk):
    return get_object_or_404(
        CompetitionEntry, competition_id=pk, leader__user=request.user
    )


class OrderView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):
        entry = get_object_or_404(
            CompetitionEntry.objects.select_for_update(of=("self",)),
            competition_id=pk,
            leader__user=request.user,
        )
        event = entry.competition
        if timezone.now() >= event.deadline:
            reject("Registration is closed.")
        if entry.members.count() < event.min_size:
            reject("Your team needs more members.")
        amount = int(event.entry_fee * 100)
        if amount < 100:
            reject("Checkout requires an entry fee of at least one rupee.")
        key, _ = credentials()
        order = getattr(entry, "checkout", None)
        if order:
            if order.payment_id:
                reject("Already paid. Open your pass.")
            if order.amount_paise != amount:
                reject("Fee mismatch. Contact the coordinator.")
        else:
            data = gateway(
                requests.post,
                "/orders",
                json={
                    "receipt": f"fest_{entry.pk}",
                    "amount": amount,
                    "currency": "INR",
                },
            )
            if (
                not re.fullmatch(r"order_[A-Za-z0-9]{1,70}", str(data.get("id")))
                or data.get("currency") != "INR"
                or data.get("amount") != amount
            ):
                raise GatewayUnavailable()
            order = CompetitionOrder.objects.create(
                entry=entry, order_id=data["id"], amount_paise=amount
            )
        return Response(
            dict(key=key, order_id=order.order_id, amount=amount, currency="INR")
        )


class Callback(serializers.Serializer):
    razorpay_order_id = serializers.CharField(max_length=80)
    razorpay_payment_id = serializers.RegexField(r"^pay_[a-zA-Z0-9]{1,60}$")
    razorpay_signature = serializers.RegexField(r"^[0-9a-f]{64}$")


def receipt(order, payment):
    if order.payment_id != payment:
        reject("This entry already has a different payment.")
    return Response({"status": "registered", "entry_id": order.entry_id})


class VerifyView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        entry = leader_entry(request, pk)
        form = Callback(data=request.data)
        form.is_valid(raise_exception=True)
        body = form.validated_data
        order = get_object_or_404(CompetitionOrder, entry=entry)
        payment = body["razorpay_payment_id"]
        _, secret = credentials()
        expected = hmac.digest(
            secret.encode(), f"{order.order_id}|{payment}".encode(), "sha256"
        ).hex()
        if body["razorpay_order_id"] != order.order_id or not hmac.compare_digest(
            expected, body["razorpay_signature"]
        ):
            reject("Payment verification failed.")
        if order.payment_id:
            return receipt(order, payment)
        result = gateway(requests.get, "/payments/" + payment)
        if (
            result.get("id") != payment
            or result.get("order_id") != order.order_id
            or result.get("currency") != "INR"
            or result.get("amount") != order.amount_paise
            or result.get("status") != "captured"
            or result.get("captured") is not True
            or result.get("amount_refunded") != 0
        ):
            reject("Payment is pending or does not match this entry.")
        # A valid callback for an existing order can arrive after registration closes.
        with transaction.atomic():
            locked = CompetitionOrder.objects.select_for_update().get(pk=order.pk)
            if locked.payment_id:
                return receipt(locked, payment)
            if locked.amount_paise != int(locked.entry.competition.entry_fee * 100):
                reject("Fee mismatch. Contact the coordinator.")
            locked.payment_id = payment
            locked.verified_at = timezone.now()
            locked.save(update_fields=["payment_id", "verified_at"])
            return receipt(locked, payment)


class PassView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        member = get_object_or_404(
            Participation, competition_id=pk, profile__user=request.user
        )
        eligible(member.entry)
        ticket, _ = ParticipantPass.objects.get_or_create(participant=member)
        data = dict(
            competition_id=pk,
            competition=member.competition.name,
            name=member.profile.full_name,
            team_name=member.entry.team_name,
            checked_in=ticket.checked_in,
        )
        if not ticket.checked_in:
            data.update(
                token=str(ticket.token),
                qr="data:image/png;base64,"
                + base64.b64encode(qr_bytes(ticket.token)).decode("ascii"),
            )
        response = Response(data)
        response["Cache-Control"] = "private, no-store"
        return response


class ScanForm(serializers.Serializer):
    token = serializers.UUIDField()


class ScanView(APIView):
    permission_classes = [IsAdminUser]

    @transaction.atomic
    def post(self, request, pk):
        form = ScanForm(data=request.data)
        form.is_valid(raise_exception=True)
        ticket = get_object_or_404(
            ParticipantPass.objects.select_for_update(of=("self",)),
            token=form.validated_data["token"],
            participant__competition_id=pk,
        )
        if ticket.checked_in:
            return Response({"detail": "Already checked in."}, status=409)
        member = ticket.participant
        eligible(member.entry)
        ticket.checked_in = timezone.now()
        ticket.scanned_by = request.user
        ticket.save(update_fields=["checked_in", "scanned_by"])
        return Response(
            dict(
                name=member.profile.full_name,
                team_name=member.entry.team_name,
                checked_in=ticket.checked_in,
            )
        )


prefix = "api/fest/competitions/<int:pk>/"
urlpatterns = [
    path(prefix + "order", OrderView.as_view()),
    path(prefix + "verify", VerifyView.as_view()),
    path(prefix + "pass", PassView.as_view()),
    path(prefix + "check-in", ScanView.as_view()),
]
