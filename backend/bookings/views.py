from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Booking
from .serializers import BookingSerializer, CancellationSerializer, TicketBookingSerializer
from .services import book_tickets, cancel_booking


class TicketBookingView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        serializer = TicketBookingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = book_tickets(
            user=request.user, event_id=pk, tickets=serializer.validated_data["tickets"]
        )
        return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)


class MyBookingsView(generics.ListAPIView):
    serializer_class = BookingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (
            Booking.objects.filter(user=self.request.user)
            .select_related("event")
            .order_by("-booked_at")
        )


class CancelBookingView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        options = {}
        if request.data != {}:
            serializer = CancellationSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            options = serializer.validated_data
        booking = cancel_booking(user=request.user, booking_id=pk, **options)
        return Response(BookingSerializer(booking).data)
