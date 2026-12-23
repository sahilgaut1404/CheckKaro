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
