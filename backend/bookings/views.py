from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import (
    BookingSerializer,
    TicketBookingSerializer,
)
from .services import book_tickets


class TicketBookingView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        serializer = TicketBookingSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        booking = book_tickets(
            user=request.user,
            event_id=pk,
            tickets=serializer.validated_data["tickets"],
        )

        return Response(
            BookingSerializer(booking).data,
            status=status.HTTP_201_CREATED,
        )