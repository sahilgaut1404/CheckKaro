from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from events.models import Event
from .availability import available_seats
from .models import Booking


@transaction.atomic
def book_tickets(user, event_id, tickets, *, verified_hold=None):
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

    if payment_required(event.ticket_price):
        if (verified_hold is None or not verified_hold.payment_id
                or verified_hold.event_id != event.pk or verified_hold.user_id != user.pk
                or verified_hold.tickets != tickets or verified_hold.unit_price != event.ticket_price):
            raise ValidationError({"detail": "Verify payment before booking."})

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

    if booking.passes.exists():
        unused = booking.passes.filter(revoked=False, checked_in__isnull=True)
        numbers = list(unused.order_by("-number").values_list("number", flat=True)[:quantity])
        if len(numbers) != quantity:
            raise ValidationError({"detail": "Only unused tickets can be cancelled."})
        unused.filter(number__in=numbers).update(revoked=True)

    booking.cancelled_tickets += quantity
    if booking.remaining_tickets == 0:
        booking.status = Booking.Status.CANCELLED
    booking.save(update_fields=["cancelled_tickets", "status"])
    event.seats_available += quantity
    event.save(update_fields=["seats_available"])
    booking.event = event
    return booking


def payment_required(price):
    return bool(getattr(settings, "RAZORPAY_TEST_MODE", False) and price > 0)


def confirm_reservation(hold):
    # The caller owns the event lock and transaction. Deactivate the hold
    # before debiting inventory so the reservation isn't counted twice.
    hold.expires_at = timezone.now()
    hold.save(update_fields=["expires_at"])
    hold.booking = book_tickets(hold.user, hold.event_id, hold.tickets, verified_hold=hold)
    hold.save(update_fields=["booking"])
    return hold.booking
