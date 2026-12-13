from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError

from .models import Event


@transaction.atomic
def add_seats(event_id, seats):

    event = get_object_or_404(
        Event.objects.select_for_update(),
        pk=event_id,
    )

    if event.seats_available + seats > 2147483647:
        raise ValidationError(
            {"seats": "Seat count exceeds the allowed limit."}
        )

    event.seats_available += seats
    event.save(update_fields=["seats_available"])

    return event