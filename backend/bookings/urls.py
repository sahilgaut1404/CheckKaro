from django.urls import path

from .views import TicketBookingView


urlpatterns = [
    path(
        "events/<int:pk>/book",
        TicketBookingView.as_view(),
        name="book-tickets",
    ),
]