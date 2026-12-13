from django.utils import timezone
from rest_framework import generics
from rest_framework.permissions import IsAdminUser

from .models import Event
from .permissions import IsAdminOrReadOnly
from .serializers import EventSerializer


class EventListCreateView(generics.ListCreateAPIView):

    serializer_class = EventSerializer
    permission_classes = [IsAdminOrReadOnly]

    def get_queryset(self):
        return Event.objects.filter(
            date_time__gt=timezone.now()
        ).order_by("date_time", "id")


class EventUpdateDeleteView(generics.RetrieveUpdateDestroyAPIView):

    queryset = Event.objects.all()
    serializer_class = EventSerializer
    permission_classes = [IsAdminUser]

    http_method_names = ["put", "delete", "options"]