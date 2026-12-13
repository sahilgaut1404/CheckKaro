from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import generics, status
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .filters import EventFilter
from .models import Event
from .permissions import IsAdminOrReadOnly
from .serializers import AddSeatsSerializer, EventSerializer
from .services import add_seats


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


class EventSearchView(generics.ListAPIView):

    serializer_class = EventSerializer
    permission_classes = [IsAuthenticated]

    filter_backends = [DjangoFilterBackend]
    filterset_class = EventFilter

    def get_queryset(self):
        return Event.objects.filter(
            date_time__gt=timezone.now()
        ).order_by("date_time", "id")


class AddSeatsView(APIView):

    permission_classes = [IsAdminUser]

    def post(self, request, pk):
        serializer = AddSeatsSerializer(data=request.data)

        serializer.is_valid(raise_exception=True)

        event = add_seats(
            event_id=pk,
            seats=serializer.validated_data["seats"],
        )

        return Response(
            EventSerializer(event).data,
            status=status.HTTP_200_OK,
        )