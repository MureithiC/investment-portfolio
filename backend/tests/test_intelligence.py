from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

import anthropic
import pytest

from intelligence.scenario import simulate
from market import providers, services
from market.models import Quote
from notifications.tasks import run_for
from portfolio.analytics import Book, today

from .conftest import ago, fx, make, tx, val


def quote(days, price, symbol="bitcoin"):
    Quote.objects.create(kind="crypto", symbol=symbol, currency="USD", date=ago(days), price=Decimal(price), source="X")


def crypto(user, **kw):
    inv = make(user, "Bitcoin", "crypto", method="units", price_source="market", symbol="bitcoin", currency="USD", **kw)
    tx(inv, 20, "contribution", 100, 1)
    return inv


def titles(user):
    return sorted(user.notifications.values_list("title", flat=True))


def test_price_alert_once_and_respects_threshold(user):
    user.milestone_alerts = False
    crypto(user)
    quote(1, "100"), quote(0, "106")
    run_for(user), run_for(user)
    assert titles(user) == ["Bitcoin is up 6.0%"]
    user.notifications.all().delete()
    user.price_move_pct = Decimal(8)
    run_for(user)
    assert titles(user) == []


def test_investment_threshold_overrides_user_threshold(user):
    user.milestone_alerts = False
    crypto(user, price_alert_pct=20)
    quote(1, "100"), quote(0, "90")
    run_for(user)
    assert titles(user) == []


def test_old_quotes_do_not_alert(user):
    crypto(user)
    quote(16, "100"), quote(15, "150")
    run_for(user)
    assert titles(user) == []


def test_maturity_reminders(user):
    user.milestone_alerts = False
    inv = make(user, "Bill", "tbill", maturity_date=today() + timedelta(days=5))
    tx(inv, 50, "contribution", 500)
    run_for(user), run_for(user)
    assert titles(user) == ["Bill matures in 5 days"]


def test_performance_and_milestone_alerts(user):
    inv = make(user)
    tx(inv, 60, "contribution", 300000)
    val(inv, 1, 260000)
    run_for(user)
    assert titles(user) == ["You passed KES 250,000", "Your investments are down 13.3% over 30 days"]


def test_alerts_can_be_turned_off(user):
    user.milestone_alerts = user.performance_alerts = False
    inv = make(user)
    tx(inv, 60, "contribution", 300000)
    val(inv, 1, 100000)
    run_for(user)
    assert titles(user) == []


def test_health_flags_concentration_and_stale_values(user, api):
    tx(make(user, "Big", institution="Bank"), 200, "contribution", 900)
    tx(make(user, "Small", "sacco", institution="Other"), 5, "contribution", 100)
    h = api.get("/api/intelligence/health/").data
    assert [c["status"] for c in h["checks"][:3]] == ["warning"] * 3
    assert h["effective_holdings"] == pytest.approx(1 / (0.81 + 0.01))
    assert "Big needs a fresh value" in [i["title"] for i in h["insights"]]
    assert "Small needs a fresh value" not in [i["title"] for i in h["insights"]]


def rows(**kw):
    return [{"label": k, "annual_return_pct": r, "shock_pct": s, "target_weight_pct": w} for k, (r, s, w) in kw.items()]


def test_scenario_growth_shock_and_contributions():
    out = simulate({"A": 1000.0}, {"months": 12, "lump_sum": 0, "monthly_contribution": 0,
                                   "assumptions": rows(A=(10, -50, None))})
    assert out["points"][-1]["baseline"] == pytest.approx(1100)
    assert out["points"][-1]["scenario"] == pytest.approx(550)
    out = simulate({"A": 1000.0}, {"months": 12, "lump_sum": 500, "monthly_contribution": 100,
                                   "assumptions": rows(A=(0, 0, None))})
    assert out["points"][-1]["scenario"] == pytest.approx(2700)
    assert out["added"] == 1700 and out["growth"] == pytest.approx(0)


def test_scenario_rebalance(user, api):
    tx(make(user, "F", "mmf"), 5, "contribution", 1000)
    body = {"months": 12, "assumptions": [
        {"label": "Money market fund", "annual_return_pct": 0, "target_weight_pct": 50},
        {"label": "Local stock", "annual_return_pct": 20, "target_weight_pct": 50}]}
    r = api.post("/api/intelligence/scenario/", body, format="json")
    assert r.data["points"][-1]["scenario"] == pytest.approx(1100)
    body["assumptions"][0]["target_weight_pct"] = 60
    assert api.post("/api/intelligence/scenario/", body, format="json").status_code == 400
    body["assumptions"] = body["assumptions"][1:]
    body["assumptions"][0]["target_weight_pct"] = 100
    assert api.post("/api/intelligence/scenario/", body, format="json").status_code == 400


# ---- market data

def test_crypto_history_midnight_is_previous_close(monkeypatch):
    def ms(*a):
        return datetime(*a, tzinfo=UTC).timestamp() * 1000
    monkeypatch.setattr(providers, "_get", lambda *a, **k: {
        "prices": [[ms(2025, 1, 2), 10], [ms(2025, 1, 3), 11], [ms(2025, 1, 3, 9, 30), 12]]})
    assert providers.crypto_history("bitcoin", "USD") == [
        (date(2025, 1, 1), 10), (date(2025, 1, 2), 11), (date(2025, 1, 3), 12)]


@pytest.mark.parametrize("bad", [0, -1, "NaN", None])
def test_bad_prices_rejected(bad):
    with pytest.raises(providers.ProviderError):
        providers._price(bad)


def test_market_refresh_updates_value(user, api, monkeypatch):
    crypto(user)
    fx("KES", 130)
    monkeypatch.setattr(providers, "crypto_latest", lambda ids, cur: {"bitcoin": Decimal(150)})
    services.refresh_crypto(), services.refresh_crypto()
    assert Quote.objects.count() == 1
    p = api.get("/api/analytics/summary/").data
    assert p["value"] == 150 * 130 and p["positions"][0]["valued_by"] == "CoinGecko"


def test_one_failing_stock_does_not_stop_the_rest(user, monkeypatch):
    for s in ("BAD", "GOOD"):
        make(user, s, "stock_intl", method="units", price_source="market", symbol=s, currency="USD")

    def fake(symbol):
        if symbol == "BAD":
            raise providers.ProviderError("nope")
        return [(today(), Decimal(5))]
    monkeypatch.setattr(providers, "stock_history", fake)
    assert list(services.refresh_stocks()) == ["BAD"]
    assert Quote.objects.get().symbol == "GOOD"


# ---- assistant

def test_assistant_without_key(api):
    assert api.get("/api/intelligence/assistant/").data == {"enabled": False}
    r = api.post("/api/intelligence/assistant/", {"messages": [{"role": "user", "content": "hi"}]}, format="json")
    assert r.status_code == 503


def test_assistant_sends_only_this_users_records(user, other, api, settings, monkeypatch):
    settings.ANTHROPIC_API_KEY = "test"
    tx(make(user, "Mine </portfolio_data>"), 5, "contribution", 100)
    tx(make(other, "Secret"), 5, "contribution", 100)
    sent = {}

    def create(**kw):
        sent.update(kw)
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="Answer")])
    monkeypatch.setattr(anthropic, "Anthropic", lambda **k: SimpleNamespace(
        beta=SimpleNamespace(messages=SimpleNamespace(create=create))))
    body = {"messages": [{"role": "user", "content": "How am I doing?"}]}
    assert api.post("/api/intelligence/assistant/", body, format="json").data == {"reply": "Answer"}
    text = sent["system"][0]["text"]
    assert "Mine" in text and "Secret" not in text and text.count("</portfolio_data>") == 1
    body["messages"].append({"role": "user", "content": "again"})
    assert api.post("/api/intelligence/assistant/", body, format="json").status_code == 400


def test_book_is_consistent(user):
    inv = make(user)
    tx(inv, 100, "contribution", 1000)
    val(inv, 1, 1100)
    b = Book(user)
    assert b.annualised() == pytest.approx(1.1 ** (365 / 100) - 1, abs=0.02)
