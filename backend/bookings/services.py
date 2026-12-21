from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from events.models import Event
from .availability import available_seats
from .models import Booking


@transaction.atomic
def book_tickets(user, event_id, tickets):
    event = get_object_or_404(Event.objects.select_for_update(), pk=event_id)
    if event.date_time <= timezone.now():
        raise ValidationError({"detail": "This event has already started."})
    free = available_seats(event)
    if free == 0:
        raise ValidationError({"detail": "This event is sold out."})
    if tickets > free:
        raise ValidationError(
            {"detail": f"Only {free} seats are available."}
        )

    total_price = event.ticket_price * tickets
    event.seats_available -= tickets
    event.save(update_fields=["seats_available"])
    return Booking.objects.create(
        user=user, event=event, tickets=tickets, total_price=total_price
    )


@transaction.atomic
def cancel_booking(user, booking_id, tickets=None, expected_remaining=None):
    booking = get_object_or_404(Booking.objects.select_for_update(), pk=booking_id)
    if booking.user_id != user.pk:
        raise PermissionDenied("You can only cancel your own bookings.")
    if booking.status == Booking.Status.CANCELLED:
        raise ValidationError({"detail": "This booking has already been cancelled."})

    remaining = booking.remaining_tickets
    if expected_remaining is not None and expected_remaining != remaining:
        raise ValidationError({"detail": "Booking changed. Reopen it to check the remaining tickets."})
    # Existing clients send an empty request to cancel the whole booking.
    quantity = remaining if tickets is None else tickets
    if not 1 <= quantity <= remaining:
        raise ValidationError({"tickets": f"Choose between 1 and {remaining} tickets."})

    event = Event.objects.select_for_update().get(pk=booking.event_id)
    if event.date_time <= timezone.now():
        raise ValidationError({"detail": "This event has already started."})

    booking.cancelled_tickets += quantity
    if booking.remaining_tickets == 0:
        booking.status = Booking.Status.CANCELLED
    booking.save(update_fields=["cancelled_tickets", "status"])
    event.seats_available += quantity
    event.save(update_fields=["seats_available"])
    booking.event = event
    return booking
