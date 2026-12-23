import hmac
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.db import connections
from django.test import override_settings, skipUnlessDBFeature
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase, APITransactionTestCase
from .models import Competition, CompetitionEntry, Participation, StudentProfile


class Fixture:
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user(username="staff", is_staff=True)
        self.outsider = User.objects.create_user(username="outsider")
        self.people = []
        for i in range(2):
            user = User.objects.create_user(username=f"p{i}")
            self.people.append(
                StudentProfile.objects.create(
                    user=user,
                    full_name=f"Person {i}",
                    college="IILM UNIVERSITY",
                    affiliation="iilm",
                    course="CS",
                    year=2,
                    enrollment_number=f"E{i}",
                    phone="9876543210",
                )
            )
        self.event = Competition.objects.create(
            name="Duet",
            venue="Hall",
            format="duo",
            min_size=2,
            max_size=2,
            eligibility="all",
            rules="One song",
            deadline=timezone.now() + timedelta(days=1),
            starts_at=timezone.now() + timedelta(days=2),
            entry_fee=500,
        )
        self.entry = CompetitionEntry.objects.create(
            competition=self.event, leader=self.people[0], team_name="Group"
        )
        for person in self.people:
            Participation.objects.create(
                competition=self.event, entry=self.entry, profile=person
            )
        self.url = f"/api/fest/competitions/{self.event.pk}"
        self.client.force_authenticate(self.people[0].user)

    def free(self):
        self.event.entry_fee = 0
        self.event.save()

    def post(self, path, data=None):
        return self.client.post(self.url + path, data or {}, format="json")

    def token(self):
        res = self.post("/pass")
        self.assertEqual(res.status_code, 200, res.content[:180])
        return res.json()["token"]


@override_settings(
    RAZORPAY_KEY_ID="rzp_test_fixture",
    RAZORPAY_KEY_SECRET="fake",
    RAZORPAY_TEST_MODE=True,
)
class CheckoutTests(Fixture, APITestCase):
    def setUp(self):
        super().setUp()
        fake = patch("festival.checkout.gateway")
        self.gateway = fake.start()
        self.addCleanup(fake.stop)
        self.gateway.return_value = dict(id="order_A", amount=50000, currency="INR")
        self.callback = dict(
            razorpay_order_id="order_A",
            razorpay_payment_id="pay_A",
            razorpay_signature=hmac.digest(b"fake", b"order_A|pay_A", "sha256").hex(),
        )

    def order(self):
        result = self.post("/order", {"amount": 1})
        self.assertEqual(result.status_code, 200, result.content[:200])
        self.gateway.return_value = dict(
            id="pay_A",
            order_id="order_A",
            amount=50000,
            currency="INR",
            status="captured",
            captured=True,
            amount_refunded=0,
        )
        return result.json()

    def test_one_order_per_team_and_fee_from_database(self):
        order = self.order()
        self.assertEqual(order["amount"], 50000)
        self.assertEqual(self.gateway.call_args.kwargs["json"]["amount"], 50000)
        self.assertEqual(self.post("/order").json(), order)
        self.gateway.assert_called_once()

    def test_only_leader_pays(self):
        self.client.force_authenticate(self.people[1].user)
        self.assertEqual(self.post("/order").status_code, 404)
        self.assertEqual(self.post("/verify", self.callback).status_code, 404)
        self.gateway.assert_not_called()

    def test_min_size_required(self):
        self.entry.members.filter(profile=self.people[1]).delete()
        self.assertEqual(self.post("/order").status_code, 400)
        self.assertEqual(self.post("/pass").status_code, 400)

    def test_closed_orders(self):
        self.event.deadline = timezone.now()
        self.event.save()
        self.assertEqual(self.post("/order").status_code, 400)
        self.gateway.assert_not_called()

    def test_pending_no_pass(self):
        self.order()
        self.assertEqual(self.post("/pass").status_code, 400)

    def test_bad_signature_or_wrong_order(self):
        self.order()
        for change in [
            dict(razorpay_signature="0" * 64),
            dict(razorpay_order_id="order_B"),
        ]:
            self.assertEqual(
                self.post("/verify", self.callback | change).status_code, 400
            )
        self.gateway.assert_called_once()

    def test_provider_mismatch(self):
        self.order()
        valid = self.gateway.return_value
        for change in [
            dict(amount=1),
            dict(status="authorized"),
            dict(currency="USD"),
            dict(captured=False),
            dict(amount_refunded=100),
            dict(order_id="order_B"),
            dict(id="pay_B"),
        ]:
            self.gateway.return_value = valid | change
            self.assertEqual(self.post("/verify", self.callback).status_code, 400)
        self.assertEqual(self.post("/pass").status_code, 400)

    def test_paid_retry_and_individual_tickets(self):
        self.order()
        for _ in range(2):
            self.assertEqual(self.post("/verify", self.callback).status_code, 200)
        self.assertEqual(self.gateway.call_count, 2)
        self.assertEqual(
            self.client.get(self.url).json()["my_entry"]["status"], "registered"
        )
        self.assertEqual(self.post("/order").status_code, 400)
        first = self.token()
        self.client.force_authenticate(self.people[1].user)
        self.assertNotEqual(first, self.token())

    def test_free_ticket_without_payment(self):
        self.free()
        self.assertEqual(self.post("/order").status_code, 400)
        code = self.token()
        self.assertEqual(self.token(), code)
        self.assertTrue(
            self.post("/pass").json()["qr"].startswith("data:image/png;base64,")
        )
        self.gateway.assert_not_called()

    def test_no_member_access(self):
        self.free()
        self.client.force_authenticate(self.outsider)
        self.assertEqual(
            self.post("/pass", {"profile": self.people[0].pk}).status_code, 404
        )

    def test_staff_only_and_reuse(self):
        self.free()
        body = {"token": self.token()}
        self.assertEqual(self.post("/check-in", body).status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.post("/check-in", body).status_code, 200)
        self.assertEqual(self.post("/check-in", body).status_code, 409)

    def test_wrong_competition(self):
        self.free()
        code = self.token()
        self.client.force_authenticate(self.admin)
        self.url = f"/api/fest/competitions/{self.event.pk+1}"
        self.assertEqual(self.post("/check-in", {"token": code}).status_code, 404)

    @override_settings(RAZORPAY_KEY_ID="rzp_live_example")
    def test_sandbox_only(self):
        self.assertEqual(self.post("/order").status_code, 503)
        self.gateway.assert_not_called()

    def test_invalid_provider_order(self):
        self.gateway.return_value = {"id": "order_A", "currency": "INR", "amount": 50}
        self.assertEqual(self.post("/order").status_code, 503)

    def test_solo_pass(self):
        self.entry.members.filter(profile=self.people[1]).delete()
        self.event.format = "solo"
        self.event.min_size = self.event.max_size = 1
        self.free()
        self.assertTrue(self.token())


class ScanRaceTests(Fixture, APITransactionTestCase):
    @skipUnlessDBFeature("has_select_for_update")
    def test_two_scanners_one_admission(self):
        self.free()
        code = self.token()
        barrier = Barrier(2)

        def scan(_):
            try:
                client = APIClient()
                client.force_authenticate(self.admin)
                barrier.wait(timeout=10)
                return client.post(
                    self.url + "/check-in", {"token": code}, format="json"
                ).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(scan, range(2))), [200, 409])
