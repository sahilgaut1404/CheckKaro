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
