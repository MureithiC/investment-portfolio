from datetime import timedelta
from decimal import Decimal

import pytest
import requests
from rest_framework.test import APIClient

from accounts.models import User
from market.models import FxRate
from portfolio.analytics import today
from portfolio.models import Investment, Portfolio, Transaction, Valuation


@pytest.fixture(autouse=True)
def isolated(settings, monkeypatch, tmp_path):
    settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    settings.CELERY_TASK_ALWAYS_EAGER = True
    settings.MEDIA_ROOT = tmp_path
    settings.ANTHROPIC_API_KEY = settings.ALPHA_VANTAGE_API_KEY = ""
    from django.core.cache import cache
    cache.clear()

    def blocked(*a, **k):
        raise AssertionError("Tests must not use the network")
    monkeypatch.setattr(requests, "get", blocked)


@pytest.fixture
def user(db):
    return User.objects.create_user("a@example.com", "pw-for-Tests-1")


@pytest.fixture
def other(db):
    return User.objects.create_user("b@example.com", "pw-for-Tests-1")


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def api(user):
    return client_for(user)


def ago(days):
    return today() - timedelta(days=days)


def make(user, name="Fund", asset_class="mmf", portfolio="Main", **kw):
    p, _ = Portfolio.objects.get_or_create(user=user, name=portfolio)
    return Investment.objects.create(portfolio=p, name=name, asset_class=asset_class, **kw)


def tx(inv, days, kind, amount, qty=None, **kw):
    return Transaction.objects.create(
        investment=inv, date=ago(days), type=kind, amount=Decimal(str(amount)),
        quantity=None if qty is None else Decimal(str(qty)), **kw)


def val(inv, days, value):
    return Valuation.objects.create(investment=inv, date=ago(days), value=Decimal(str(value)))


def fx(currency, rate):
    FxRate.objects.create(currency=currency, date=today(), rate=Decimal(str(rate)), source="test")
