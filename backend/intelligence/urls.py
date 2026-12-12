from django.conf import settings
from django.urls import path
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from portfolio.analytics import Book, allocation, class_label
from portfolio.api import book_for

from .assistant import AssistantInput, ask
from .health import health
from .scenario import ScenarioInput, simulate


class HealthView(APIView):
    def get(self, request):
        return Response(health(book_for(request)))


class ScenarioView(APIView):
    def post(self, request):
        s = ScenarioInput(data=request.data)
        s.is_valid(raise_exception=True)
        book = Book(request.user)
        current = {g["label"]: float(g["value"]) for g in allocation(book, class_label)}
        return Response({"currency": book.base, **simulate(current, s.validated_data)})


class AssistantView(APIView):
    throttle_classes = [ScopedRateThrottle]

    def get_throttles(self):
        self.throttle_scope = "assistant" if self.request.method == "POST" else None
        return super().get_throttles()

    def get(self, request):
        return Response({"enabled": bool(settings.ANTHROPIC_API_KEY)})

    def post(self, request):
        s = AssistantInput(data=request.data)
        s.is_valid(raise_exception=True)
        return Response({"reply": ask(Book(request.user), s.validated_data["messages"])})


urlpatterns = [
    path("health/", HealthView.as_view()),
    path("scenario/", ScenarioView.as_view()),
    path("assistant/", AssistantView.as_view()),
]
