from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class Event(models.Model):

    event_code = models.CharField(
        max_length=30,
        unique=True,
        error_messages={
            "unique": "An event with this code already exists."
        },
    )

    name = models.CharField(max_length=200)

    venue = models.CharField(max_length=250)

    category = models.CharField(max_length=100)

    date_time = models.DateTimeField()

    ticket_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[
            MinValueValidator(
                Decimal("0.00"),
                message="Ticket price cannot be negative.",
            )
        ],
    )

    seats_available = models.PositiveIntegerField(
        validators=[
            MinValueValidator(
                0,
                message="Available seats cannot be negative.",
            )
        ],
    )

    class Meta:
        ordering = ["date_time", "id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ticket_price__gte=0),
                name="event_ticket_price_non_negative",
            ),
        ]

    def __str__(self):
        return f"{self.event_code} - {self.name}"