from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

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