import logging
from collections import defaultdict
from decimal import Decimal

from django.db.models import Max
from django.utils import timezone

from accounts.models import CURRENCIES

from . import providers
from .models import FxRate, Quote

log = logging.getLogger(__name__)
CRYPTO_SOURCE, STOCK_SOURCE, FX_SOURCE = "CoinGecko", "Alpha Vantage", "ExchangeRate-API"


class Converter:
    def __init__(self):
        self.per_usd = {"USD": Decimal(1)}
        self.info = {}
        for r in FxRate.objects.order_by("currency", "-date").distinct("currency"):
            self.per_usd[r.currency] = r.rate
            self.info[r.currency] = r

    def rate(self, source, target):
        if source == target:
            return Decimal(1)
        if source not in self.per_usd or target not in self.per_usd:
            return None
        return self.per_usd[target] / self.per_usd[source]


def _key(inv):
    return inv.market_kind, inv.symbol, inv.currency


def quotes_for(investments):
    """{investment id: [(date, price, source), ...] ascending}"""
    linked = [i for i in investments if i.market_kind and i.symbol]
    if not linked:
        return {}
    by_key = defaultdict(list)
    rows = Quote.objects.filter(symbol__in={i.symbol for i in linked}).order_by("date")
    for q in rows:
        by_key[(q.kind, q.symbol, q.currency)].append((q.date, q.price, q.source))
    return {i.id: by_key[_key(i)] for i in linked}


def _save(kind, symbol, currency, prices, source):
    now = timezone.now()
    Quote.objects.bulk_create(
        [Quote(kind=kind, symbol=symbol, currency=currency, date=d, price=p, source=source, fetched_at=now)
         for d, p in prices],
        update_conflicts=True, unique_fields=["kind", "symbol", "currency", "date"],
        update_fields=["price", "source", "fetched_at"],
    )


def tracked(kind):
    from portfolio.models import Investment

    qs = Investment.objects.filter(price_source="market").exclude(symbol="")
    qs = qs.filter(asset_class="crypto") if kind == "crypto" else qs.exclude(asset_class="crypto")
    return sorted(set(qs.values_list("symbol", "currency")))


def refresh_fx():
    day, rates = providers.fx_latest()
    now = timezone.now()
    FxRate.objects.bulk_create(
        [FxRate(currency=c, date=day, rate=rates[c], source=FX_SOURCE, fetched_at=now)
         for c in CURRENCIES if c in rates],
        update_conflicts=True, unique_fields=["currency", "date"],
        update_fields=["rate", "source", "fetched_at"],
    )


def refresh_crypto():
    by_currency = defaultdict(list)
    for symbol, currency in tracked("crypto"):
        by_currency[currency].append(symbol)
    today = timezone.now().date()  # CoinGecko days are UTC days
    for currency, ids in by_currency.items():
        for i in range(0, len(ids), 100):
            for symbol, price in providers.crypto_latest(ids[i:i + 100], currency).items():
                _save("crypto", symbol, currency, [(today, price)], CRYPTO_SOURCE)


def refresh_stocks():
    """Fetch every tracked ticker; one failure does not stop the rest."""
    errors = {}
    for symbol, currency in tracked("stock"):
        try:
            _save("stock", symbol, currency, providers.stock_history(symbol), STOCK_SOURCE)
        except providers.ProviderError as e:
            errors[symbol] = str(e)
            log.warning("Stock refresh failed for %s: %s", symbol, e)
    return errors


def backfill(kind, symbol, currency):
    if kind == "crypto":
        _save(kind, symbol, currency, providers.crypto_history(symbol, currency), CRYPTO_SOURCE)
    else:
        _save(kind, symbol, currency, providers.stock_history(symbol), STOCK_SOURCE)


def status_for(user):
    from portfolio.models import Investment

    converter = Converter()
    investments = Investment.objects.filter(portfolio__user=user)
    latest = {
        (q.kind, q.symbol, q.currency): q
        for q in Quote.objects.order_by("kind", "symbol", "currency", "-date").distinct("kind", "symbol", "currency")
    }
    instruments = []
    for i in investments.filter(price_source="market"):
        q = latest.get(_key(i))
        instruments.append({
            "investment": i.id, "name": i.name, "symbol": i.symbol, "currency": i.currency,
            "price": q and q.price, "date": q and q.date, "source": q and q.source,
            "fetched_at": q and q.fetched_at,
        })
    rates = [
        {"currency": c, "rate": converter.rate(c, user.base_currency),
         "date": converter.info[c].date if c in converter.info else None, "source": FX_SOURCE}
        for c in sorted(set(investments.values_list("currency", flat=True)) | {"USD", "EUR", "GBP"})
        if c != user.base_currency
    ]
    from django.conf import settings

    return {
        "base_currency": user.base_currency,
        "instruments": instruments,
        "rates": rates,
        "stocks_enabled": bool(settings.ALPHA_VANTAGE_API_KEY),
        "last_fx_fetch": FxRate.objects.aggregate(m=Max("fetched_at"))["m"],
    }
