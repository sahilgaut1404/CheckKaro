from unittest.mock import patch

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase


User = get_user_model()


class ChatbotTests(APITestCase):

    def setUp(self):
        self.url = "/api/chatbot/ask"

        self.user = User.objects.create_user(
            username="sahil",
            password="SecurePass@123",
        )

        self.client.force_authenticate(user=self.user)

    def ask(self, message):
        return self.client.post(
            self.url,
            {"message": message},
            format="json",
        )

    @patch("chatbot.views.answer_question", create=True)
    def test_authenticated_user_can_ask_question(self, mock_answer):
        mock_answer.return_value = "There are three upcoming events."

        response = self.ask("Show me upcoming events")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["answer"],
            "There are three upcoming events.",
        )

    def test_unauthenticated_user_cannot_access_chatbot(self):
        self.client.force_authenticate(user=None)

        response = self.ask("Show my bookings")

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_empty_message_is_rejected(self):
        response = self.ask("")

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_whitespace_message_is_rejected(self):
        response = self.ask("     ")

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_missing_message_is_rejected(self):
        response = self.client.post(
            self.url,
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_long_message_is_rejected(self):
        response = self.ask("a" * 1001)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    @patch("chatbot.views.answer_question", create=True)
    def test_chatbot_receives_authenticated_user(self, mock_answer):
        mock_answer.return_value = "You have two active tickets."

        response = self.ask("Show my bookings")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        mock_answer.assert_called_once_with(
            user=self.user,
            message="Show my bookings",
        )

    @patch("chatbot.views.answer_question", create=True)
    def test_hinglish_query_is_supported(self, mock_answer):
        mock_answer.return_value = "Delhi mein do concerts hain."

        response = self.ask("Delhi mein koi concert hai?")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(
            response.data["answer"],
            "Delhi mein do concerts hain.",
        )

    @patch("chatbot.views.answer_question", create=True)
    def test_chatbot_handles_service_failure(self, mock_answer):
        mock_answer.side_effect = TimeoutError(
            "Gemini request timed out"
        )

        response = self.ask("Show upcoming events")

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

        self.assertIn("detail", response.data)