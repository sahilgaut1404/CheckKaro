from django.db.models import Sum
from django.utils import timezone

from .models import SeatHold


def available_seats(event, context=None):
    # Inventory is debited only on confirmation. Expired holds drop out on read.
    cache = context if context is not None else {}
    if "_held_tickets" not in cache:
        totals = (
            SeatHold.objects.filter(expires_at__gt=timezone.now(), booking__isnull=True)
            .values("event_id").annotate(quantity=Sum("tickets"))
        )
        if context is None:
            totals = totals.filter(event_id=event.pk)
        cache["_held_tickets"] = {row["event_id"]: row["quantity"] for row in totals}
    return max(0, event.seats_available - cache["_held_tickets"].get(event.pk, 0))
