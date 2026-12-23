"""MOSAIC competition registration. Audience tickets use the existing bookings API."""

import secrets
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.urls import path
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated, IsAdminUser, SAFE_METHODS
from rest_framework.response import Response
from rest_framework.views import APIView
from .checkout import paid, urlpatterns as checkout_urls
from .models import Competition, CompetitionEntry, Participation, StudentProfile


class CompetitionForm(serializers.ModelSerializer):
    class Meta:
        model = Competition
        fields = (
            "id",
            "name",
            "venue",
            "format",
            "min_size",
            "max_size",
            "eligibility",
            "rules",
            "deadline",
            "starts_at",
            "entry_fee",
            "prize_pool",
        )

    def validate(self, data):
        def value(key):
            return data.get(key, getattr(self.instance, key, None))

        low, high, kind = value("min_size"), value("max_size"), value("format")
        if (
            (kind == "solo" and (low, high) != (1, 1))
            or (kind == "duo" and (low, high) != (2, 2))
            or (kind == "team" and not 2 <= low <= high)
        ):
            raise ValidationError(
                "Solo requires one member, duo two, and teams at least two with a valid maximum."
            )
        if value("deadline") >= value("starts_at"):
            raise ValidationError(
                "Registration must close before the competition starts."
            )
        if 0 < (value("entry_fee") or 0) < 1:
            raise ValidationError("A paid competition must cost at least one rupee.")
        if any((value(field) or 0) < 0 for field in ("entry_fee", "prize_pool")):
            raise ValidationError("Amounts cannot be negative.")
        if self.instance and self.instance.entries.exists():
            frozen = {
                "format",
                "min_size",
                "max_size",
                "eligibility",
                "entry_fee",
                "prize_pool",
                "rules",
            }
            if any(value(k) != getattr(self.instance, k) for k in frozen):
                raise ValidationError(
                    "Only the name, venue and dates can change after registration begins."
                )
        return data


class RegisterForm(serializers.Serializer):
    team_name = serializers.CharField(max_length=80, required=False)


class JoinForm(serializers.Serializer):
    code = serializers.RegexField(r"^[a-fA-F0-9]{16}$")


def describe(entry, user=None):
    competition = entry.competition
    names = [member.profile.full_name for member in entry.members.all()]
    if len(names) < competition.min_size:
        state = "incomplete" if timezone.now() >= competition.deadline else "forming"
    else:
        # Fees apply once per entry. Never issue paid admission from a client flag.
        state = (
            "payment_pending"
            if competition.entry_fee and not paid(entry)
            else "registered"
        )
    info = dict(id=entry.pk, team_name=entry.team_name, members=names, status=state)
    if user and entry.leader.user_id == user.pk and entry.invite_code:
        info["invite_code"] = entry.invite_code
    return info


class ManageCompetition(APIView):
    def get_permissions(self):
        return (
            [IsAuthenticated()]
            if self.request.method in SAFE_METHODS
            else [IsAdminUser()]
        )


class CompetitionList(ManageCompetition):
    def get(self, request):
        items = Competition.objects.order_by("starts_at", "pk")
        return Response(CompetitionForm(items, many=True).data)

    def post(self, request):
        form = CompetitionForm(data=request.data)
        form.is_valid(raise_exception=True)
        form.save()
        return Response(form.data, status=201)


class CompetitionDetails(ManageCompetition):
    def get(self, request, pk):
        item = get_object_or_404(Competition, pk=pk)
        entry = item.entries.filter(members__profile__user=request.user).first()
        return Response(
            {
                **CompetitionForm(item).data,
                "my_entry": describe(entry, request.user) if entry else None,
            }
        )

    @transaction.atomic
    def patch(self, request, pk):
        item = get_object_or_404(Competition.objects.select_for_update(), pk=pk)
        form = CompetitionForm(item, data=request.data, partial=True)
        form.is_valid(raise_exception=True)
        form.save()
        return Response(form.data)


class EnterCompetition(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk, joining=False):
        form = (JoinForm if joining else RegisterForm)(data=request.data)
        form.is_valid(raise_exception=True)
        # Serialize joins, creation and staff edits against the same competition row.
        item = get_object_or_404(Competition.objects.select_for_update(), pk=pk)
        profile = (
            StudentProfile.objects.select_for_update().filter(user=request.user).first()
        )
        if not profile:
            raise ValidationError({"detail": "Complete your student profile first."})
        if timezone.now() >= item.deadline:
            raise ValidationError({"detail": "Registration is closed."})
        if item.eligibility == "iilm" and profile.affiliation != "iilm":
            raise ValidationError(
                {"detail": "This competition is for IILM students only."}
            )
        if Participation.objects.filter(competition=item, profile=profile).exists():
            raise ValidationError(
                {"detail": "You have already entered this competition."}
            )
        if joining:
            entry = item.entries.filter(
                invite_code=form.validated_data["code"].upper()
            ).first()
            if not entry or item.format == "solo":
                raise ValidationError(
                    {"detail": "Invalid invitation for this competition."}
                )
            if entry.members.count() >= item.max_size:
                raise ValidationError({"detail": "This team is full."})
        else:
            solo = item.format == "solo"
            name = "" if solo else form.validated_data.get("team_name", "")
            if not solo and not name:
                raise ValidationError({"team_name": "Enter your team name."})
            entry = CompetitionEntry.objects.create(
                competition=item,
                leader=profile,
                team_name=name,
                invite_code=None if solo else secrets.token_hex(8).upper(),
            )
        Participation.objects.create(competition=item, entry=entry, profile=profile)
        return Response(describe(entry, request.user), status=201)


class Roster(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request, pk):
        item = get_object_or_404(Competition, pk=pk)
        entries = item.entries.order_by("pk").prefetch_related("members__profile")
        return Response([describe(entry) for entry in entries])


urlpatterns = [
    *checkout_urls,
    path("api/fest/competitions", CompetitionList.as_view()),
    path("api/fest/competitions/<int:pk>", CompetitionDetails.as_view()),
    path("api/fest/competitions/<int:pk>/register", EnterCompetition.as_view()),
    path(
        "api/fest/competitions/<int:pk>/join",
        EnterCompetition.as_view(),
        {"joining": True},
    ),
    path("api/fest/competitions/<int:pk>/roster", Roster.as_view()),
]
