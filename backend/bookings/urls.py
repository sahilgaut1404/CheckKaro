from django.urls import path

from .views import (
    CancelBookingView,
    MyBookingsView,
    TicketBookingView,
)


urlpatterns = [
    path(
        "events/<int:pk>/book",
        TicketBookingView.as_view(),
        name="book-tickets",
    ),
    path(
        "bookings/me",
        MyBookingsView.as_view(),
        name="my-bookings",
    ),
    path(
        "bookings/<int:pk>/cancel",
        CancelBookingView.as_view(),
        name="cancel-booking",
    ),
]