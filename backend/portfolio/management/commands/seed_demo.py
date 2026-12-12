"""Creates a demo account with invented holdings, for trying the app locally (DEBUG only)."""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import User
from market import services
from market.providers import ProviderError
from notifications.tasks import run_for
from portfolio.analytics import today
from portfolio.models import Investment, Portfolio, Transaction, Valuation

EMAIL, PASSWORD = "demo@example.com", "demo-Portfolio-2026"


class Command(BaseCommand):
    help = __doc__

    def handle(self, **options):
        if not settings.DEBUG:
            raise CommandError("Demo data is only available when DEBUG=1.")
        User.objects.filter(email=EMAIL).delete()
        with transaction.atomic():
            user = self.build()
        try:
            services.refresh_fx()
            services.backfill("crypto", "bitcoin", "USD")
        except ProviderError as e:
            self.stderr.write(f"Market data not loaded: {e}")
        run_for(user)
        self.stdout.write(f"Demo account ready: {EMAIL} (password is in {__name__.rsplit('.', 1)[-1]}.py)")

    def build(self):
        now = today()
        user = User.objects.create_user(EMAIL, PASSWORD, name="Demo Investor")
        main = Portfolio.objects.create(user=user, name="Everyday wealth", category="growth")
        later = Portfolio.objects.create(user=user, name="Retirement", category="retirement")

        def inv(portfolio, name, asset_class, institution, **kw):
            return Investment.objects.create(
                portfolio=portfolio, name=name, asset_class=asset_class, institution=institution, **kw)

        def tx(i, days_ago, kind, amount, qty=None, **kw):
            Transaction.objects.create(investment=i, type=kind, date=now - timedelta(days=days_ago),
                                       amount=amount, quantity=qty, **kw)

        def val(i, days_ago, value, source="statement"):
            Valuation.objects.create(investment=i, date=now - timedelta(days=days_ago), value=value, source=source)

        mmf = inv(main, "Example Money Market Fund", "mmf", "Example Asset Managers", interest_rate=11)
        tx(mmf, 400, "contribution", 200000)
        balance = Decimal(200000)
        for m in range(12, -1, -1):
            day = m * 30 + 3
            interest = (balance * Decimal("0.009")).quantize(Decimal("0.01"))
            tx(mmf, day, "interest", interest, reinvested=True)
            tx(mmf, day, "contribution", 15000)
            balance += interest + 15000
        val(mmf, 2, balance)

        sacco = inv(main, "Example SACCO deposits", "sacco", "Example SACCO")
        tx(sacco, 390, "contribution", 150000)
        for m in range(12, 0, -1):
            tx(sacco, m * 30, "contribution", 5000)
        tx(sacco, 250, "dividend", 14200)

        bill = inv(main, "364-day Treasury bill", "tbill", "Central Bank", interest_rate=Decimal("9.8"),
                   maturity_date=now + timedelta(days=18))
        tx(bill, 346, "contribution", 270000)
        val(bill, 5, 293500)

        stock = inv(main, "Example Telecom shares", "stock_local", "Example Brokers", method="units")
        tx(stock, 300, "contribution", 90000, 5000)
        tx(stock, 120, "dividend", 3250)
        tx(stock, 60, "withdrawal", 21500, 1000)
        for days, price in ((240, "17.20"), (180, "19.50"), (60, "21.50"), (4, "20.10")):
            val(stock, days, Decimal(price), "manual")

        btc = inv(main, "Bitcoin", "crypto", "Example Exchange", currency="USD", method="units",
                  price_source="market", symbol="bitcoin")
        tx(btc, 200, "contribution", 1500, Decimal("0.025"))

        land = inv(later, "Plot of land", "real_estate", "")
        tx(land, 700, "contribution", 850000)
        val(land, 200, 980000, "appraisal")

        pension = inv(later, "Example Pension Plan", "pension", "Example Pensions")
        tx(pension, 720, "contribution", 320000)
        val(pension, 365, 352000)
        val(pension, 20, 391000)
        return user
