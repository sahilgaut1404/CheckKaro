from django.conf import settings
from django.http import FileResponse, JsonResponse
from django.urls import path
from rest_framework.throttling import UserRateThrottle
from chatbot.views import ChatbotView
from .urls import urlpatterns as api_routes


class ChatLimit(UserRateThrottle):
    scope = "chat"


class DemoChat(ChatbotView):
    throttle_classes = [ChatLimit]


def frontend(request):
    response = FileResponse((settings.BASE_DIR / "web" / "index.html").open("rb"))
    response["Cache-Control"] = "no-cache"
    return response


def health(request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("", frontend),
    path("bookings", frontend),
    path("admin", frontend),
    path("healthz", health),
    path("api/chatbot/ask", DemoChat.as_view()),
    *api_routes,
]
