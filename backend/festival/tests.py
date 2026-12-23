from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase


class ProfileTests(APITestCase):
    url = "/api/fest/profile"

    def setUp(self):
        User = get_user_model()
        self.me = User.objects.create_user(username="student1", email="student1@example.org")
        self.other = User.objects.create_user(username="student2", email="student2@example.org")
        self.client.force_authenticate(self.me)
        self.data = dict(full_name="Demo Student", affiliation="iilm", enrollment_number="cs001",
                         course="BTech", year=3, phone="9876543210")

    def save(self, **changes):
        return self.client.put(self.url, self.data | changes, format="json")

    def test_login_required(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.assertEqual(self.save().status_code, 401)

    def test_existing_user_starts_without_a_profile(self):
        self.assertEqual(self.client.get(self.url).json(), {"profile": None})

    def test_iilm_uses_account_email(self):
        response = self.save(email="another@example.org", college="Other")
        self.assertEqual(response.status_code, 201)
        profile = response.json()["profile"]
        self.assertEqual(profile["email"], self.me.email)
        self.assertEqual(profile["college"], "IILM UNIVERSITY")

    def test_external_college_required(self):
        self.assertEqual(self.save(affiliation="external").status_code, 400)
        self.assertEqual(self.save(affiliation="external", college="D College").status_code, 201)

    def test_one_profile_per_account(self):
        self.assertEqual(self.save().status_code, 201)
        self.assertEqual(self.save(year=4).status_code, 200)
        self.assertEqual(self.client.get(self.url).json()["profile"]["year"], 4)

    def test_profile_is_private(self):
        self.assertEqual(self.save(user=self.other.pk, is_staff=True).status_code, 201)
        self.me.refresh_from_db()
        self.assertFalse(self.me.is_staff)
        self.client.force_authenticate(self.other)
        self.assertIsNone(self.client.get(self.url).json()["profile"])

    def test_duplicate_registration(self):
        self.assertEqual(self.save().status_code, 201)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.save(enrollment_number=" CS001 ").status_code, 409)

    def test_same_number_in_different_colleges(self):
        self.assertEqual(self.save().status_code, 201)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.save(affiliation="external", college="Other College").status_code, 201)

    def test_invalid_details(self):
        for change in [dict(phone="123"), dict(course=" "), dict(year=0),
                       dict(enrollment_number=" "), dict(affiliation="admin"), dict(full_name="")]:
            with self.subTest(change=change):
                self.assertEqual(self.save(**change).status_code, 400)
