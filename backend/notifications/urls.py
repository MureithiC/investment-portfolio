from django.urls import path
from rest_framework import serializers
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Notification
from .tasks import run_for


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "kind", "title", "body", "investment", "read", "created_at"]


class ListView(APIView):
    def get(self, request):
        qs = request.user.notifications.all()
        return Response({
            "unread": qs.filter(read=False).count(),
            "items": NotificationSerializer(qs[:100], many=True).data,
        })


class CheckView(APIView):
    def post(self, request):
        run_for(request.user)
        return Response(status=204)


class ReadView(APIView):
    def post(self, request, pk=None):
        qs = request.user.notifications.all()
        if pk:
            get_object_or_404(qs, pk=pk)
            qs = qs.filter(pk=pk)
        qs.update(read=True)
        return Response(status=204)


urlpatterns = [
    path("", ListView.as_view()),
    path("check/", CheckView.as_view()),
    path("read/", ReadView.as_view()),
    path("<int:pk>/read/", ReadView.as_view()),
]
