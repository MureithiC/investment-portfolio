from django.urls import path
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from . import providers, services


class ProviderUnavailable(APIException):
    status_code = 502


class StatusView(APIView):
    def get(self, request):
        return Response(services.status_for(request.user))


class SearchView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "market"

    def get(self, request):
        query = request.query_params.get("q", "").strip()[:60]
        if len(query) < 2:
            return Response([])
        try:
            return Response(providers.crypto_search(query))
        except providers.ProviderError as e:
            raise ProviderUnavailable(str(e))


class RefreshView(APIView):
    """Refresh exchange rates and crypto now. Stocks stay on their daily schedule (25 calls a day)."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "market"

    def post(self, request):
        try:
            services.refresh_fx()
            services.refresh_crypto()
        except providers.ProviderError as e:
            raise ProviderUnavailable(str(e))
        return Response(services.status_for(request.user))


urlpatterns = [
    path("status/", StatusView.as_view()),
    path("search/", SearchView.as_view()),
    path("refresh/", RefreshView.as_view()),
]
