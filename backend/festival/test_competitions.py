from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.db import connections
from django.test import skipUnlessDBFeature
from rest_framework.test import APIClient, APITransactionTestCase
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase
from .models import StudentProfile


class CompetitionTests(APITestCase):
    root = "/api/fest/competitions"

    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user(username="coordinator", is_staff=True)
        self.students = []
        for i in range(4):
            user = User.objects.create_user(username=f"member{i}")
            self.students.append(user)
            StudentProfile.objects.create(
                user=user,
                full_name=f"Student {i}",
                affiliation="external" if i == 3 else "iilm",
                college="Other College" if i == 3 else "IILM UNIVERSITY",
                enrollment_number=f"test{i}",
                course="CS",
                year=3,
                phone="9876543210",
            )
        self.client.force_authenticate(self.admin)
        now = timezone.now()
        self.payload = dict(
            name="Dance Battle",
            venue="Stage A",
            format="team",
            min_size=2,
            max_size=3,
            eligibility="all",
            rules="Perform for three minutes.",
            deadline=(now + timedelta(days=1)).isoformat(),
            starts_at=(now + timedelta(days=2)).isoformat(),
            entry_fee="0.00",
            prize_pool="5000.00",
        )

    def create(self, **kwargs):
        self.client.force_authenticate(self.admin)
        result = self.client.post(self.root, self.payload | kwargs, format="json")
        self.assertEqual(result.status_code, 201, result.content[:300])
        self.url = f"{self.root}/{result.json()['id']}"
        self.client.force_authenticate(self.students[0])

    def register(self, name="Rhythm"):
        return self.client.post(
            self.url + "/register", {"team_name": name}, format="json"
        )

    def join(self, student, code):
        self.client.force_authenticate(self.students[student])
        return self.client.post(self.url + "/join", {"code": code}, format="json")

    def test_login_required(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.root).status_code, 401)

    def test_staff_only_creation(self):
        self.client.force_authenticate(self.students[0])
        self.assertEqual(
            self.client.post(self.root, self.payload, format="json").status_code, 403
        )

    def test_invalid_sizes(self):
        for fmt, low, high in [
            ("solo", 1, 2),
            ("duo", 1, 2),
            ("team", 1, 4),
            ("team", 4, 2),
        ]:
            data = self.payload | dict(format=fmt, min_size=low, max_size=high)
            self.assertEqual(
                self.client.post(self.root, data, format="json").status_code, 400
            )

    def test_invalid_deadline_and_amounts(self):
        for fields in [
            dict(deadline=self.payload["starts_at"]),
            dict(entry_fee="-1"),
            dict(prize_pool="-1"),
            dict(rules=" "),
        ]:
            self.assertEqual(
                self.client.post(
                    self.root, self.payload | fields, format="json"
                ).status_code,
                400,
            )

    def test_solo_entry(self):
        self.create(format="solo", min_size=1, max_size=1)
        result = self.client.post(self.url + "/register", {}, format="json")
        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.json()["status"], "registered")
        self.assertNotIn("invite_code", result.json())

    def test_duo(self):
        self.create(format="duo", max_size=2)
        entry = self.register().json()
        self.assertEqual(entry["status"], "forming")
        self.assertEqual(
            self.join(1, entry["invite_code"]).json()["status"], "registered"
        )

    def test_paid_team_pending_once_minimum_reached(self):
        self.create(entry_fee="750.00")
        code = self.register().json()["invite_code"]
        self.assertEqual(self.join(1, code.lower()).json()["status"], "payment_pending")

    def test_maximum_enforced(self):
        self.create()
        code = self.register().json()["invite_code"]
        self.assertEqual(self.join(1, code).status_code, 201)
        self.assertEqual(self.join(2, code).status_code, 201)
        self.assertEqual(self.join(3, code).status_code, 400)

    def test_cannot_join_two_teams(self):
        self.create()
        code = self.register().json()["invite_code"]
        self.client.force_authenticate(self.students[1])
        self.assertEqual(self.register("Pulse").status_code, 201)
        self.assertEqual(self.join(1, code).status_code, 400)

    def test_duplicate_entry(self):
        self.create()
        self.assertEqual(self.register().status_code, 201)
        self.assertEqual(self.register("Other").status_code, 400)

    def test_wrong_competition_code(self):
        self.create()
        code = self.register().json()["invite_code"]
        self.create(name="Another competition")
        self.assertEqual(self.join(1, code).status_code, 400)
        self.assertEqual(self.register().status_code, 201)

    def test_profile_required(self):
        self.create()
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.register().status_code, 400)

    def test_external_restricted_on_both_paths(self):
        self.create(eligibility="iilm")
        code = self.register().json()["invite_code"]
        self.assertEqual(self.join(3, code).status_code, 400)
        self.assertEqual(self.register("Other").status_code, 400)

    def test_external_allowed_for_open_competitions(self):
        self.create()
        code = self.register().json()["invite_code"]
        self.assertEqual(self.join(3, code).status_code, 201)

    def test_closed_registration(self):
        from .models import Competition

        self.create()
        code = self.register().json()["invite_code"]
        Competition.objects.update(deadline=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.join(1, code).status_code, 400)
        self.assertEqual(self.register("Other").status_code, 400)

    def test_team_requires_name(self):
        self.create()
        self.assertEqual(self.register(" ").status_code, 400)

    def test_private_invite(self):
        self.create()
        code = self.register().json()["invite_code"]
        self.assertNotIn("invite_code", self.join(1, code).json())
        self.client.force_authenticate(self.students[2])
        self.assertIsNone(self.client.get(self.url).json()["my_entry"])
        self.assertNotIn(code, self.client.get(self.root).content.decode())
        self.assertEqual(self.client.get(self.url + "/roster").status_code, 403)

    def test_staff_roster(self):
        self.create()
        self.register()
        self.client.force_authenticate(self.admin)
        records = self.client.get(self.url + "/roster").json()
        self.assertEqual(records[0]["members"], ["Student 0"])
        self.assertNotIn("invite_code", records[0])

    def test_details_and_edit_permissions(self):
        self.create()
        self.assertEqual(
            self.client.get(self.url).json()["rules"], self.payload["rules"]
        )
        self.assertEqual(
            self.client.patch(self.url, {"venue": "B"}, format="json").status_code, 403
        )
        self.client.force_authenticate(self.admin)
        self.assertEqual(
            self.client.patch(self.url, {"venue": "B"}, format="json").status_code, 200
        )

    def test_existing_entries_protect_terms(self):
        self.create()
        self.register()
        self.client.force_authenticate(self.admin)
        self.assertEqual(
            self.client.patch(self.url, {"entry_fee": "50"}, format="json").status_code,
            400,
        )


class LastPlaceTests(APITransactionTestCase):
    @skipUnlessDBFeature("has_select_for_update")
    def test_only_one_student_gets_last_place(self):
        from .models import Competition, Participation

        students = []
        for i in range(3):
            student = get_user_model().objects.create_user(username=f"racer{i}")
            StudentProfile.objects.create(
                user=student,
                full_name=f"Student {i}",
                affiliation="iilm",
                college="IILM UNIVERSITY",
                enrollment_number=f"cs{i}",
                course="CS",
                year=1,
                phone="9876543210",
            )
            students.append(student)
        event = Competition.objects.create(
            name="Duet",
            venue="Stage",
            rules="One song",
            eligibility="all",
            format="duo",
            min_size=2,
            max_size=2,
            deadline=timezone.now() + timedelta(days=1),
            starts_at=timezone.now() + timedelta(days=2),
        )
        url = f"/api/fest/competitions/{event.pk}"
        self.client.force_authenticate(students[0])
        code = self.client.post(
            url + "/register", {"team_name": "Stars"}, format="json"
        ).json()["invite_code"]
        barrier = Barrier(2)

        def attempt(student):
            try:
                client = APIClient()
                client.force_authenticate(student)
                barrier.wait(timeout=10)
                return client.post(
                    url + "/join", {"code": code}, format="json"
                ).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt, students[1:]))
        self.assertEqual(sorted(results), [201, 400])
        self.assertEqual(Participation.objects.filter(competition=event).count(), 2)
