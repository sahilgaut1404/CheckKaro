from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from events.models import Event
from .models import Booking


@transaction.atomic
def book_tickets(user, event_id, tickets):

    event = get_object_or_404(
        Event.objects.select_for_update(),
        pk=event_id,
    )

    if event.date_time <= timezone.now():
        raise ValidationError(
            {"detail": "This event has already started."}
        )

    if event.seats_available == 0:
        raise ValidationError(
            {"detail": "This event is sold out."}
        )

    if tickets > event.seats_available:
        raise ValidationError(
            {
                "detail": (
                    f"Only {event.seats_available} seats are available."
                )
            }
        )

    total_price = event.ticket_price * tickets

    event.seats_available -= tickets
    event.save(update_fields=["seats_available"])

    booking = Booking.objects.create(
        user=user,
        event=event,
        tickets=tickets,
        total_price=total_price,
    )

    return booking


@transaction.atomic
def cancel_booking(user, booking_id):

    booking = get_object_or_404(
        Booking.objects.select_for_update(),
        pk=booking_id,
    )

    if booking.user_id != user.id:
        raise PermissionDenied(
            "You can only cancel your own bookings."
        )

    if booking.status == Booking.Status.CANCELLED:
        raise ValidationError(
            {"detail": "This booking has already been cancelled."}
        )

    event = Event.objects.select_for_update().get(
        pk=booking.event_id
    )

    if event.date_time <= timezone.now():
        raise ValidationError(
            {
                "detail": (
                    "Bookings cannot be cancelled after "
                    "the event has started."
                )
            }
        )

    event.seats_available += booking.tickets
    event.save(update_fields=["seats_available"])

    booking.status = Booking.Status.CANCELLED
    booking.save(update_fields=["status"])

    booking.event = event

    return booking