from types import SimpleNamespace
from unittest.mock import patch

from django.core.exceptions import PermissionDenied
from django.test import SimpleTestCase, override_settings
from langchain_core.messages import AIMessage, ToolMessage

from .services import answer_question, build_tools, run_query


@override_settings(GOOGLE_API_KEY="test-only", GEMINI_MODEL="gemini-3.5-flash-lite")
class BaatKaroServiceTests(SimpleTestCase):
    def setUp(self):
        self.user = SimpleNamespace(is_authenticated=True, is_active=True)
        self.tools = build_tools(self.user)

    def test_anonymous_user_rejected(self):
        with self.assertRaises(PermissionDenied):
            build_tools(None)

    def test_only_eight_read_only_tools(self):
        self.assertEqual(set(self.tools), {
            "search_events", "recommend_events", "check_seat_availability",
            "get_my_bookings", "get_booking_details", "get_cancelled_bookings",
            "get_total_spending", "check_cancellation_eligibility",
        })

    @patch("chatbot.services.db.get_booking_details")
    def test_booking_query_uses_signed_in_user(self, query):
        query.return_value = {"booking_id": 12}
        run_query(self.tools, "get_booking_details", {"booking_id": 12})
        query.assert_called_once_with(self.user, 12)

    @patch("chatbot.services.db.get_my_bookings")
    def test_model_cannot_override_user(self, query):
        result = run_query(self.tools, "get_my_bookings", {"user_id": 99})
        self.assertIn("error", result)
        query.assert_not_called()

    def test_write_tools_rejected(self):
        self.assertIn("error", run_query(self.tools, "cancel_booking", {}))

    def test_invalid_date_rejected(self):
        result = run_query(self.tools, "search_events", {"start_date": "bad-date"})
        self.assertIn("error", result)

    @patch("chatbot.services.db.search_events")
    @patch("chatbot.services.ChatGoogleGenerativeAI")
    def test_search_result_sent_back_to_model(self, constructor, search):
        search.return_value = [{"name": "Delhi Half Marathon"}]
        model = constructor.return_value
        model.bind_tools.return_value.invoke.return_value = AIMessage(
            content="", tool_calls=[{"name": "search_events", "id": "call1",
                                     "args": {"venue": "Delhi", "max_price": 500}}]
        )
        model.invoke.return_value = AIMessage(content="Delhi Half Marathon")
        result = answer_question(user=self.user, message="Delhi events up to ₹500")
        self.assertEqual(result, "Delhi Half Marathon")
        self.assertEqual(search.call_args.kwargs["max_price"], 500)
        output = model.invoke.call_args.args[0][-1]
        self.assertIsInstance(output, ToolMessage)
        self.assertIn("Delhi Half Marathon", output.content)
