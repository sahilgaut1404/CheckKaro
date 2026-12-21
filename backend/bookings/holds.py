from datetime import timedelta
from math import ceil

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.urls import path
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from events.models import Event
from .availability import available_seats
from .models import SeatHold
from .serializers import BookingSerializer, TicketBookingSerializer
from .services import confirm_reservation, payment_required
from .payments import urlpatterns as payment_urls
from .tickets import urlpatterns as ticket_urls


def lock_event(pk):
    return get_object_or_404(Event.objects.select_for_update(), pk=pk)


class CreateHold(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):
        data = TicketBookingSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        quantity = data.validated_data["tickets"]
        event = lock_event(pk)
        now = timezone.now()
        if event.date_time <= now:
            raise ValidationError({"detail": "This event has already started."})

        pending = SeatHold.objects.filter(event=event, booking__isnull=True)
        pending.filter(expires_at__lte=now).delete()
        hold = pending.filter(user=request.user).first()
        if hold:
            if hold.tickets != quantity or hold.unit_price != event.ticket_price:
                raise ValidationError({"detail": "You already have a hold. Release it or wait for it to expire."})
        else:
            free = available_seats(event)
            if quantity > free:
                raise ValidationError({"detail": f"Only {free} seats are available."})
            hold = SeatHold.objects.create(
                user=request.user, event=event, tickets=quantity, unit_price=event.ticket_price,
                expires_at=min(now + timedelta(minutes=5), event.date_time),
            )
        return Response({
            "id": str(hold.pk), "tickets": hold.tickets,
            "payment_required": payment_required(hold.unit_price),
            "total_price": str(hold.unit_price * hold.tickets),
            "expires_at": hold.expires_at.isoformat(),
            "seconds_left": max(0, ceil((hold.expires_at - timezone.now()).total_seconds())),
        }, status=201)


class ConfirmHold(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk, hold_id):
        event = lock_event(pk)
        hold = get_object_or_404(SeatHold, pk=hold_id, event=event, user=request.user)
        if hold.booking_id:
            return Response(BookingSerializer(hold.booking).data)
        if hold.expires_at <= timezone.now():
            raise ValidationError({"detail": "Your hold expired. Choose your tickets again."})
        if hold.unit_price != event.ticket_price:
            raise ValidationError({"detail": "The price changed. Release your seats and try again."})

        if payment_required(hold.unit_price):
            raise ValidationError({"detail": "Verify payment before booking."})
        booking = confirm_reservation(hold)
        return Response(BookingSerializer(booking).data, status=201)


class ReleaseHold(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk, hold_id):
        event = lock_event(pk)
        SeatHold.objects.filter(
            pk=hold_id, event=event, user=request.user, booking__isnull=True
        ).delete()
        return Response(status=204)


urlpatterns = ticket_urls + payment_urls + [
    path("api/events/<int:pk>/holds", CreateHold.as_view()),
    path("api/events/<int:pk>/holds/<uuid:hold_id>/confirm", ConfirmHold.as_view()),
    path("api/events/<int:pk>/holds/<uuid:hold_id>/release", ReleaseHold.as_view()),
]
