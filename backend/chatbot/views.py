from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import ChatbotSerializer
from .services import answer_question, ChatbotUnavailable


class ChatbotView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChatbotSerializer(data=request.data)

        serializer.is_valid(raise_exception=True)

        message = serializer.validated_data["message"]

        try:
            answer = answer_question(
                user=request.user,
                message=message,
            )

            return Response(
                {"answer": answer},
                status=status.HTTP_200_OK,
            )

        except (ChatbotUnavailable, TimeoutError):
            return Response(
                {
                    "detail": (
                        "Baat Karo is temporarily unavailable. "
                        "Please try again later."
                    )
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )