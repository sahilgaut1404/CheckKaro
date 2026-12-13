from decimal import Decimal

from django.db.models import Q
from django.utils import timezone

from bookings.models import Booking
from events.models import Event


def format_event(event):
    return {
        "event_id": event.id,
        "event_code": event.event_code,
        "name": event.name,
        "venue": event.venue,
        "category": event.category,
        "date_time": timezone.localtime(
            event.date_time
        ).strftime("%d %B %Y, %I:%M %p IST"),
        "ticket_price": str(event.ticket_price),
        "seats_available": event.seats_available,
    }


def search_events(
    keyword=None,
    venue=None,
    category=None,
    min_price=None,
    max_price=None,
    start_date=None,
    end_date=None,
):
    events = Event.objects.filter(
        date_time__gt=timezone.now()
    )

    if keyword:
        events = events.filter(
            Q(name__icontains=keyword)
            | Q(venue__icontains=keyword)
            | Q(category__icontains=keyword)
        )

    if venue:
        events = events.filter(venue__icontains=venue)

    if category:
        events = events.filter(category__icontains=category)

    if min_price is not None:
        events = events.filter(ticket_price__gte=min_price)

    if max_price is not None:
        events = events.filter(ticket_price__lte=max_price)

    if start_date:
        events = events.filter(date_time__date__gte=start_date)

    if end_date:
        events = events.filter(date_time__date__lte=end_date)

    events = events.order_by("date_time", "id")[:20]

    return [format_event(event) for event in events]


def check_seat_availability(event_name):
    events = Event.objects.filter(
        name__icontains=event_name,
        date_time__gt=timezone.now(),
    ).order_by("date_time")[:10]

    return [
        {
            "event": event.name,
            "venue": event.venue,
            "event_code": event.event_code,
            "available_seats": event.seats_available,
            "ticket_price": str(event.ticket_price),
            "sold_out": event.seats_available == 0,
        }
        for event in events
    ]


def get_my_bookings(user):
    bookings = (
        Booking.objects.filter(user=user)
        .select_related("event")
        .order_by("-booked_at")
    )

    return [
        {
            "booking_id": booking.id,
            "event": booking.event.name,
            "venue": booking.event.venue,
            "event_date": timezone.localtime(
                booking.event.date_time
            ).strftime("%d %B %Y, %I:%M %p IST"),
            "original_tickets": booking.tickets,
            "active_tickets": booking.remaining_tickets,
            "cancelled_tickets": booking.cancelled_tickets,
            "original_amount": str(booking.total_price),
            "active_amount": str(booking.remaining_total),
            "status": booking.status,
        }
        for booking in bookings[:20]
    ]


def get_booking_details(user, booking_id):
    booking = (
        Booking.objects.filter(
            user=user,
            id=booking_id,
        )
        .select_related("event")
        .first()
    )

    if not booking:
        return {"message": "Booking not found."}

    return {
        "booking_id": booking.id,
        "event": booking.event.name,
        "venue": booking.event.venue,
        "original_tickets": booking.tickets,
        "remaining_tickets": booking.remaining_tickets,
        "cancelled_tickets": booking.cancelled_tickets,
        "total_price": str(booking.total_price),
        "remaining_total": str(booking.remaining_total),
        "status": booking.status,
        "booked_at": timezone.localtime(
            booking.booked_at
        ).strftime("%d %B %Y, %I:%M %p IST"),
    }


def check_cancellation_eligibility(user, booking_id):
    booking = (
        Booking.objects.filter(
            user=user,
            id=booking_id,
        )
        .select_related("event")
        .first()
    )

    if not booking:
        return {"message": "Booking not found."}

    if booking.status == Booking.Status.CANCELLED:
        return {
            "eligible": False,
            "reason": "This booking is already cancelled.",
        }

    if booking.event.date_time <= timezone.now():
        return {
            "eligible": False,
            "reason": "The event has already started.",
        }

    return {
        "eligible": True,
        "event": booking.event.name,
        "cancellable_tickets": booking.remaining_tickets,
        "message": "You can cancel tickets from My Bookings.",
    }


def get_cancelled_bookings(user):
    bookings = (
        Booking.objects.filter(
            user=user,
            cancelled_tickets__gt=0,
        )
        .select_related("event")
        .order_by("-booked_at")
    )

    return [
        {
            "booking_id": booking.id,
            "event": booking.event.name,
            "cancelled_tickets": booking.cancelled_tickets,
            "remaining_tickets": booking.remaining_tickets,
            "status": booking.status,
        }
        for booking in bookings[:20]
    ]


def get_total_spending(user):
    bookings = Booking.objects.filter(user=user)

    original_amount = Decimal("0.00")
    active_amount = Decimal("0.00")
    total_tickets = 0
    cancelled_tickets = 0

    for booking in bookings:
        original_amount += booking.total_price
        active_amount += booking.remaining_total
        total_tickets += booking.remaining_tickets
        cancelled_tickets += booking.cancelled_tickets

    return {
        "total_bookings": len(bookings),
        "active_tickets": total_tickets,
        "cancelled_tickets": cancelled_tickets,
        "original_booking_value": str(original_amount),
        "active_booking_value": str(active_amount),
        "cancelled_booking_value": str(
            original_amount - active_amount
        ),
        "currency": "INR",
    }


def recommend_events(budget=None, category=None, venue=None):
    events = Event.objects.filter(
        date_time__gt=timezone.now(),
        seats_available__gt=0,
    )

    if budget is not None:
        events = events.filter(ticket_price__lte=budget)

    if category:
        events = events.filter(category__icontains=category)

    if venue:
        events = events.filter(venue__icontains=venue)

    events = events.order_by(
        "ticket_price",
        "date_time",
    )[:5]

    return [format_event(event) for event in events]