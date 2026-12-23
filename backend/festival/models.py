import uuid
from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models


class StudentProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    full_name = models.CharField(max_length=120)
    affiliation = models.CharField(max_length=8, choices=[("iilm", "IILM"), ("external", "Other college")])
    college = models.CharField(max_length=160)
    enrollment_number = models.CharField(max_length=50)
    course = models.CharField(max_length=100)
    year = models.PositiveSmallIntegerField()
    phone = models.CharField(max_length=10, validators=[
        RegexValidator(r"^[6-9][0-9]{9}$", "Enter a 10 digit Indian mobile number.")
    ])

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["college", "enrollment_number"], name="fest_unique_student"),
        ]


class Competition(models.Model):
    name = models.CharField(max_length=140)
    venue = models.CharField(max_length=180)
    format = models.CharField(
        max_length=4, choices=[("solo", "Solo"), ("duo", "Duo"), ("team", "Team")]
    )
    min_size = models.PositiveSmallIntegerField()
    max_size = models.PositiveSmallIntegerField()
    eligibility = models.CharField(
        max_length=4, choices=[("all", "All colleges"), ("iilm", "IILM only")]
    )
    rules = models.TextField()
    deadline = models.DateTimeField()
    starts_at = models.DateTimeField()
    entry_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    prize_pool = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(deadline__lt=models.F("starts_at")),
                name="fest_dates",
            ),
            models.CheckConstraint(
                condition=models.Q(entry_fee__gte=0, prize_pool__gte=0),
                name="fest_amounts",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(format="solo", min_size=1, max_size=1)
                    | models.Q(format="duo", min_size=2, max_size=2)
                    | models.Q(
                        format="team",
                        min_size__gte=2,
                        max_size__gte=models.F("min_size"),
                    )
                ),
                name="fest_sizes",
            ),
        ]


class CompetitionEntry(models.Model):
    competition = models.ForeignKey(
        Competition, on_delete=models.PROTECT, related_name="entries"
    )
    leader = models.ForeignKey(StudentProfile, on_delete=models.PROTECT)
    team_name = models.CharField(max_length=80, blank=True)
    invite_code = models.CharField(
        max_length=16, unique=True, null=True, editable=False
    )


class Participation(models.Model):
    competition = models.ForeignKey(Competition, on_delete=models.PROTECT)
    entry = models.ForeignKey(
        CompetitionEntry, on_delete=models.CASCADE, related_name="members"
    )
    profile = models.ForeignKey(StudentProfile, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["competition", "profile"], name="fest_entry_once"
            )
        ]


class CompetitionOrder(models.Model):
    entry = models.OneToOneField(CompetitionEntry, on_delete=models.PROTECT, related_name="checkout")
    amount_paise = models.PositiveBigIntegerField()
    order_id = models.CharField(max_length=80, unique=True)
    payment_id = models.CharField(max_length=80, unique=True, null=True)
    verified_at = models.DateTimeField(null=True)


class ParticipantPass(models.Model):
    participant = models.OneToOneField(Participation, on_delete=models.CASCADE, related_name="entry_pass")
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    checked_in = models.DateTimeField(null=True)
    scanned_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
