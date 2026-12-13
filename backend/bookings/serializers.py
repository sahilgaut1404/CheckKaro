from rest_framework import serializers

from events.serializers import EventSerializer
from .models import Booking


class TicketBookingSerializer(serializers.Serializer):
    tickets = serializers.IntegerField(
        min_value=1,
        error_messages={
            "required": "Ticket count is required.",
            "invalid": "Ticket count must be a whole number.",
            "min_value": "You must book at least one ticket.",
        },
    )


class CancellationSerializer(serializers.Serializer):
    tickets = serializers.IntegerField(min_value=1)
    expected_remaining = serializers.IntegerField(min_value=1, required=False)


class BookingSerializer(serializers.ModelSerializer):
    event = EventSerializer(read_only=True)
    remaining_tickets = serializers.IntegerField(read_only=True)
    remaining_total = serializers.DecimalField(
        max_digits=20, decimal_places=2, read_only=True
    )

    class Meta:
        model = Booking
        fields = [
            "id", "user", "event", "tickets", "total_price", "booked_at",
            "status", "cancelled_tickets", "remaining_tickets", "remaining_total",
        ]
        read_only_fields = fields
