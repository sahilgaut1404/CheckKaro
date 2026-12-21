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

    def to_representation(self, instance):
        from bookings.availability import available_seats
        data = super().to_representation(instance)
        data["bookable_seats"] = available_seats(instance, self.context)
        return data

    def update(self, instance, validated_data):
        from django.db import transaction
        from django.utils import timezone
        from bookings.models import SeatHold

        with transaction.atomic():
            locked = type(instance).objects.select_for_update().get(pk=instance.pk)
            if SeatHold.objects.filter(
                event=locked, booking__isnull=True, expires_at__gt=timezone.now()
            ).exists():
                raise serializers.ValidationError({"detail": "Seats are on hold. Try editing again in five minutes."})
            if validated_data.get("seats_available", locked.seats_available) == instance.seats_available:
                validated_data.pop("seats_available", None)
            return super().update(locked, validated_data)


class AddSeatsSerializer(serializers.Serializer):

    seats = serializers.IntegerField(
        min_value=1,
        error_messages={
            "required": "Seat count is required.",
            "invalid": "Seat count must be a whole number.",
            "min_value": "You must add at least one seat.",
        },
    )