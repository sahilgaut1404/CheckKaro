import base64
from io import BytesIO
from zoneinfo import ZoneInfo

import qrcode
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import path
from django.utils import timezone
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfgen import canvas
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from events.models import Event
from .models import Booking, EntryPass

IST = ZoneInfo("Asia/Kolkata")


def qr_bytes(token):
    buffer = BytesIO()
    qrcode.make(str(token), box_size=8, border=4).save(buffer, format="PNG")
    return buffer.getvalue()


def pdf_bytes(ticket):
    booking = ticket.booking
    event = booking.event
    output = BytesIO()
    page = canvas.Canvas(output, pagesize=(420, 624))
    page.setTitle(f"CheckKaro | Booking {booking.pk} | Ticket {ticket.number}")
    page.setFillColorRGB(.09, .09, .13)
    page.rect(0, 552, 420, 72, fill=1, stroke=0)
    page.setFillColorRGB(1, 1, 1)
    page.setFont("Helvetica-Bold", 20)
    page.drawString(26, 581, "CheckKaro")
    page.setFont("Helvetica", 11)
    page.drawRightString(394, 583, f"BOOKING #{booking.pk}    /    TICKET {ticket.number}")
    page.setFillColorRGB(.78, .19, .13)
    page.setFont("Helvetica-Bold", 11)
    page.drawString(26, 525, event.event_code)
    page.setFillColorRGB(.09, .09, .13)
    y = 499
    for value, font, size in [(event.name, "Helvetica-Bold", 18), (event.venue, "Helvetica", 13)]:
        while size > 5 and (len(simpleSplit(value, font, size, 368)) > 3 or
                            any(page.stringWidth(word, font, size) > 368 for word in value.split())):
            size -= 1
        page.setFont(font, size)
        for line in simpleSplit(value, font, size, 368):
            if page.stringWidth(line, font, size) > 368:
                line = line[:95] + "..."
                while page.stringWidth(line, font, size) > 368:
                    line = line[:-4] + "..."
            page.drawString(26, y, line)
            y -= size + 3
        y -= 6
    page.setFont("Helvetica-Bold", 12)
    page.drawString(26, 354, event.date_time.astimezone(IST).strftime("%d %b %Y, %I:%M %p IST"))
    page.drawRightString(394, 354, f"INR {booking.total_price / booking.tickets:,.2f}")
    page.setStrokeColorRGB(.78, .78, .8)
    page.setDash(4, 4)
    page.line(26, 327, 394, 327)
    page.drawImage(ImageReader(BytesIO(qr_bytes(ticket.token))), 98, 94, 224, 224)
    page.setFont("Courier", 11)
    page.drawCentredString(210, 78, str(ticket.token))
    page.setFont("Helvetica-Bold", 13)
    page.drawCentredString(210, 48, "Admit one")
    page.setFont("Helvetica", 10)
    page.drawCentredString(210, 29, "Keep this code private. Only the first valid scan admits entry.")
    page.save()
    return output.getvalue()


class Tickets(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        # Issue once on first use, including bookings created before this migration.
        with transaction.atomic():
            booking = get_object_or_404(Booking.objects.select_for_update(), pk=pk, user=request.user)
            if booking.status != Booking.Status.CONFIRMED or not booking.remaining_tickets:
                raise ValidationError({"detail": "This booking has been cancelled."})
            if not booking.passes.exists():
                EntryPass.objects.bulk_create(
                    [EntryPass(booking=booking, number=i) for i in range(1, booking.remaining_tickets + 1)],
                    batch_size=500,
                )
            passes = list(booking.passes.filter(revoked=False).order_by("number"))
        response = Response([{
            "number": item.number,
            "checked_in": item.checked_in,
            "token": str(item.token) if not item.checked_in else None,
            "qr": "data:image/png;base64," + base64.b64encode(qr_bytes(item.token)).decode()
                  if not item.checked_in else None,
        } for item in passes])
        response["Cache-Control"] = "private, no-store"
        return response


class TicketPDF(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk, number):
        ticket = get_object_or_404(
            EntryPass.objects.select_related("booking__event"), booking_id=pk, number=number,
            booking__user=request.user, booking__status=Booking.Status.CONFIRMED,
            revoked=False, checked_in__isnull=True,
        )
        response = HttpResponse(pdf_bytes(ticket), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="CheckKaro-{pk}-{number}.pdf"'
        response["Cache-Control"] = "private, no-store"
        return response


class ScanData(serializers.Serializer):
    token = serializers.UUIDField()
    event_code = serializers.CharField(max_length=100)


class CheckIn(APIView):
    permission_classes = [IsAdminUser]

    @transaction.atomic
    def post(self, request):
        data = ScanData(data=request.data)
        data.is_valid(raise_exception=True)
        token = data.validated_data["token"]
        booking_id = get_object_or_404(EntryPass, token=token).booking_id
        # Cancellation uses the same booking lock, then the event and pass.
        booking = get_object_or_404(Booking.objects.select_for_update(), pk=booking_id)
        event = get_object_or_404(Event.objects.select_for_update(),
                                  pk=booking.event_id, event_code=data.validated_data["event_code"])
        ticket = get_object_or_404(EntryPass.objects.select_for_update(), token=token, booking=booking)
        if ticket.revoked or booking.status != Booking.Status.CONFIRMED:
            return Response({"detail": "Ticket cancelled."}, status=409)
        if ticket.checked_in:
            return Response({"detail": "Ticket already used."}, status=409)
        if event.date_time.astimezone(IST).date() < timezone.localdate(timezone=IST):
            return Response({"detail": "Event date has passed."}, status=409)
        ticket.checked_in = timezone.now()
        ticket.save(update_fields=["checked_in"])
        return Response({"event": event.name, "number": ticket.number, "booking": booking.pk})


urlpatterns = [
    path("api/bookings/<int:pk>/tickets", Tickets.as_view()),
    path("api/bookings/<int:pk>/tickets/<int:number>.pdf", TicketPDF.as_view()),
    path("api/tickets/check-in", CheckIn.as_view()),
]
