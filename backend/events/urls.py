from django.urls import path

from .views import (
    AddSeatsView,
    EventListCreateView,
    EventSearchView,
    EventUpdateDeleteView,
)


urlpatterns = [
    path(
        "events",
        EventListCreateView.as_view(),
        name="event-list-create",
    ),
    path(
        "events/search",
        EventSearchView.as_view(),
        name="event-search",
    ),
    path(
        "events/<int:pk>",
        EventUpdateDeleteView.as_view(),
        name="event-update-delete",
    ),
    path(
        "events/<int:pk>/add-seats",
        AddSeatsView.as_view(),
        name="add-seats",
    ),
]