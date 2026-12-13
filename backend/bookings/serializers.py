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


class BookingSerializer(serializers.ModelSerializer):

    event = EventSerializer(read_only=True)

    class Meta:
        model = Booking

        fields = [
            "id",
            "user",
            "event",
            "tickets",
            "total_price",
            "booked_at",
            "status",
        ]

        read_only_fields = fields