from rest_framework import serializers
from .models import StudentProfile


class ProfileSerializer(serializers.ModelSerializer):
    college = serializers.CharField(required=False, allow_blank=True, max_length=160)
    year = serializers.IntegerField(min_value=1, max_value=32767)
    email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = StudentProfile
        fields = ("full_name", "email", "affiliation", "college", "enrollment_number",
                  "course", "year", "phone")
        validators = []

    def validate(self, data):
        if data["affiliation"] == "iilm":
            data["college"] = "IILM UNIVERSITY"
        else:
            name = " ".join(data.get("college", "").split()).upper()
            if not name or name in {"IILM", "IILM UNIVERSITY"} or len(name) > 160:
                raise serializers.ValidationError({"college": "Enter your other college's name."})
            data["college"] = name
        code = data["enrollment_number"].upper()
        if len(code) > 50 or any(c.isspace() for c in code):
            raise serializers.ValidationError({"enrollment_number": "Use up to 50 characters without spaces."})
        data["enrollment_number"] = code
        return data
