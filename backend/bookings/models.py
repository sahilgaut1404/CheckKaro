import uuid

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from events.models import Event


class Booking(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bookings"
    )
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="bookings")
    tickets = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    cancelled_tickets = models.PositiveIntegerField(default=0)
    total_price = models.DecimalField(max_digits=20, decimal_places=2)
    booked_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.CONFIRMED
    )

    class Meta:
        ordering = ["-booked_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(cancelled_tickets__lte=models.F("tickets")),
                name="booking_cancelled_within_quantity",
            ),
            models.CheckConstraint(
                condition=models.Q(tickets__gte=1),
                name="booking_minimum_one_ticket",
            ),
            models.CheckConstraint(
                condition=models.Q(total_price__gte=0),
                name="booking_non_negative_total",
            ),
        ]

    @property
    def remaining_tickets(self):
        return self.tickets - self.cancelled_tickets

    @property
    def remaining_total(self):
        return (self.total_price / self.tickets) * self.remaining_tickets

    def __str__(self):
        return f"{self.user.username} - {self.event.name}"


class SeatHold(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    event = models.ForeignKey(Event, on_delete=models.CASCADE)
    tickets = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    order_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    payment_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    unit_price = models.DecimalField(max_digits=20, decimal_places=2)
    expires_at = models.DateTimeField()
    booking = models.OneToOneField(Booking, null=True, blank=True, on_delete=models.CASCADE)

    class Meta:
        indexes = [models.Index(fields=["event", "expires_at"], name="hold_event_expiry")]
        constraints = [
            models.CheckConstraint(condition=models.Q(tickets__gte=1), name="hold_positive_tickets"),
        ]


class EntryPass(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="passes")
    number = models.PositiveIntegerField()
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    checked_in = models.DateTimeField(null=True, blank=True)
    revoked = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["booking", "number"], name="unique_pass_number")
        ]
