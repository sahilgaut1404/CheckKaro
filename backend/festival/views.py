from django.db import IntegrityError, transaction
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import StudentProfile
from .serializers import ProfileSerializer


class MyProfile(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = StudentProfile.objects.filter(user=request.user).first()
        return Response({"profile": ProfileSerializer(profile).data if profile else None})

    def put(self, request):
        form = ProfileSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                profile, created = StudentProfile.objects.update_or_create(
                    user=request.user, defaults=form.validated_data
                )
        except IntegrityError:
            if StudentProfile.objects.filter(
                college=form.validated_data["college"],
                enrollment_number=form.validated_data["enrollment_number"]
            ).exclude(user=request.user).exists():
                return Response({"detail": "This college and enrollment number are already registered."}, status=409)
            raise
        return Response({"profile": ProfileSerializer(profile).data}, status=201 if created else 200)
