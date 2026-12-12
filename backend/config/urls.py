from django.http import JsonResponse
from django.urls import include, path

urlpatterns = [
    path("api/health/", lambda request: JsonResponse({"status": "ok"})),
    path("api/auth/", include("accounts.urls")),
    path("api/market/", include("market.urls")),
    path("api/notifications/", include("notifications.urls")),
    path("api/intelligence/", include("intelligence.urls")),
    path("api/", include("portfolio.urls")),
]
