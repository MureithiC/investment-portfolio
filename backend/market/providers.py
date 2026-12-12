"""External market data. Each function returns plain data or raises ProviderError."""
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation

import requests
from django.conf import settings

COINGECKO = "https://api.coingecko.com/api/v3"
CRYPTO_CURRENCIES = {"USD", "EUR", "GBP"}
STOCK_CURRENCIES = {"USD"}


class ProviderError(Exception):
    pass


def _get(url, params=None, headers=None):
    try:
        r = requests.get(url, params=params, headers=headers, timeout=20)
        r.raise_for_status()
        return r.json()
    except requests.HTTPError as e:
        # Built from the status only: the request URL can contain an API key.
        raise ProviderError(f"The data provider answered with HTTP {e.response.status_code}") from None
    except (requests.RequestException, ValueError):
        raise ProviderError("The data provider could not be reached") from None


def _coingecko(path, **params):
    key = settings.COINGECKO_API_KEY
    return _get(COINGECKO + path, params, {"x-cg-demo-api-key": key} if key else None)


def _price(value):
    try:
        price = Decimal(str(value))
    except InvalidOperation:
        raise ProviderError("The data provider returned an unreadable price") from None
    if not price.is_finite() or price <= 0:
        raise ProviderError("The data provider returned an invalid price")
    return price


def crypto_search(query):
    coins = _coingecko("/search", query=query).get("coins", [])[:8]
    return [{"symbol": c["id"], "name": f"{c['name']} ({c['symbol'].upper()})"} for c in coins]


def crypto_latest(ids, currency):
    """{id: price}"""
    data = _coingecko("/simple/price", ids=",".join(ids), vs_currencies=currency.lower())
    return {i: _price(v[currency.lower()]) for i, v in data.items() if v.get(currency.lower())}


def crypto_history(coin_id, currency, days=365):
    data = _coingecko(f"/coins/{coin_id}/market_chart", vs_currency=currency.lower(), days=days, interval="daily")
    out = {}
    for ms, price in data.get("prices", []):
        at = datetime.fromtimestamp(ms / 1000, UTC)
        # A point stamped midnight is the close of the day before.
        day = at.date() - timedelta(days=1) if (at.hour, at.minute) == (0, 0) else at.date()
        out[day] = _price(price)
    return sorted(out.items())


def stock_history(ticker):
    """About 100 trading days of closes for a US-listed stock."""
    if not settings.ALPHA_VANTAGE_API_KEY:
        raise ProviderError("Stock prices need an ALPHA_VANTAGE_API_KEY")
    data = _get("https://www.alphavantage.co/query", {
        "function": "TIME_SERIES_DAILY", "symbol": ticker, "outputsize": "compact",
        "apikey": settings.ALPHA_VANTAGE_API_KEY,
    })
    series = data.get("Time Series (Daily)")
    if not series:
        # Alpha Vantage reports bad symbols and rate limits with HTTP 200.
        raise ProviderError("No stock prices returned: unknown ticker or daily limit reached")
    return sorted((date.fromisoformat(d), _price(v["4. close"])) for d, v in series.items())


def fx_latest():
    """(date, {currency: units per USD})"""
    data = _get("https://open.er-api.com/v6/latest/USD")
    if data.get("result") != "success":
        raise ProviderError("No exchange rates returned")
    day = datetime.fromtimestamp(data["time_last_update_unix"], UTC).date()
    return day, {c: _price(r) for c, r in data["rates"].items()}
