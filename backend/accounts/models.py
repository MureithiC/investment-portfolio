from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

CURRENCIES = [
    "KES", "USD", "EUR", "GBP", "UGX", "TZS", "RWF", "ETB", "ZAR", "NGN", "GHS",
    "AED", "CAD", "AUD", "CHF", "CNY", "INR", "JPY",
]
CURRENCY_CHOICES = [(c, c) for c in CURRENCIES]


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra):
        user = self.model(email=email.strip().lower(), **extra)
        user.set_password(password)
        user.save()
        return user


def _pct(default):
    return models.DecimalField(
        max_digits=5, decimal_places=2, default=default,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
    )


class User(AbstractBaseUser):
    email = models.EmailField(unique=True)
    name = models.CharField(max_length=120, blank=True)
    base_currency = models.CharField(max_length=3, choices=CURRENCY_CHOICES, default="KES")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # Alert preferences
    price_alerts = models.BooleanField(default=True)
    maturity_alerts = models.BooleanField(default=True)
    performance_alerts = models.BooleanField(default=True)
    milestone_alerts = models.BooleanField(default=True)
    price_move_pct = _pct(5)
    performance_drop_pct = _pct(10)
    concentration_pct = _pct(40)
    maturity_days = models.PositiveSmallIntegerField(
        default=30, validators=[MinValueValidator(1), MaxValueValidator(365)]
    )

    objects = UserManager()
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
