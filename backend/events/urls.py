from django.urls import path

from .views import EventListCreateView, EventUpdateDeleteView


urlpatterns = [
    path(
        "events",
        EventListCreateView.as_view(),
        name="event-list-create",
    ),
    path(
        "events/<int:pk>",
        EventUpdateDeleteView.as_view(),
        name="event-update-delete",
    ),
]