from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import generics, serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User

COOKIE = "refresh_token"
COOKIE_PATH = "/api/auth/"


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id", "email", "name", "base_currency", "price_alerts", "maturity_alerts",
            "performance_alerts", "milestone_alerts", "price_move_pct", "performance_drop_pct",
            "concentration_pct", "maturity_days",
        ]
        read_only_fields = ["email"]


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    class Meta:
        model = User
        fields = ["email", "name", "password", "base_currency"]
        extra_kwargs = {"email": {"validators": []}}

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate(self, data):
        try:
            validate_password(data["password"], User(email=data["email"], name=data.get("name", "")))
        except DjangoValidationError as e:
            raise serializers.ValidationError({"password": e.messages})
        return data

    def create(self, data):
        return User.objects.create_user(**data)


def session_response(user, status=200):
    """Access token in the body (kept in memory); refresh token in an HttpOnly cookie."""
    refresh = RefreshToken.for_user(user)
    response = Response({"access": str(refresh.access_token), "user": UserSerializer(user).data}, status=status)
    response.set_cookie(
        COOKIE, str(refresh), max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
        path=COOKIE_PATH, httponly=True, samesite="Strict", secure=not settings.DEBUG,
    )
    return response


class PublicAuthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def get_authenticate_header(self, request):
        return "Bearer"  # without this, DRF turns a failed sign-in into a 403


class RegisterView(PublicAuthView):
    def post(self, request):
        s = RegisterSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return session_response(s.save(), 201)


class LoginView(PublicAuthView):
    def post(self, request):
        email = str(request.data.get("email", "")).strip().lower()
        user = authenticate(request, username=email, password=str(request.data.get("password", "")))
        if not user:
            raise AuthenticationFailed("Incorrect email or password.")
        return session_response(user)


class RefreshView(PublicAuthView):
    throttle_classes = []

    def post(self, request):
        try:
            token = RefreshToken(request.COOKIES.get(COOKIE, ""))
            user = User.objects.get(pk=token["user_id"], is_active=True)
        except (TokenError, User.DoesNotExist, KeyError):
            raise AuthenticationFailed("Session expired.")
        return Response({"access": str(token.access_token), "user": UserSerializer(user).data})


class LogoutView(PublicAuthView):
    throttle_classes = []

    def post(self, request):
        try:
            RefreshToken(request.COOKIES.get(COOKIE, "")).blacklist()
        except TokenError:
            pass
        response = Response(status=204)
        response.delete_cookie(COOKIE, path=COOKIE_PATH, samesite="Strict")
        return response


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user
