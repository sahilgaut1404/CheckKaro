from django.contrib import admin
from django.urls import include, path


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/", include("events.urls")),
    path("api/", include("bookings.urls")),
    path("api/chatbot/", include("chatbot.urls")),
]

from bookings.holds import urlpatterns as hold_urls
urlpatterns = hold_urls + urlpatterns
