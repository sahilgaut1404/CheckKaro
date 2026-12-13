from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from .models import Event


class EventSerializer(serializers.ModelSerializer):

    event_code = serializers.CharField(
        max_length=30,
        validators=[
            UniqueValidator(
                queryset=Event.objects.all(),
                message="An event with this code already exists.",
            )
        ],
    )

    class Meta:
        model = Event

        fields = [
            "id",
            "event_code",
            "name",
            "venue",
            "category",
            "date_time",
            "ticket_price",
            "seats_available",
        ]

        read_only_fields = ["id"]


class AddSeatsSerializer(serializers.Serializer):

    seats = serializers.IntegerField(
        min_value=1,
        error_messages={
            "required": "Seat count is required.",
            "invalid": "Seat count must be a whole number.",
            "min_value": "You must add at least one seat.",
        },
    )