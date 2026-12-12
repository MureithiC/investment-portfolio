import io
from decimal import Decimal

import openpyxl
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from accounts.models import User
from portfolio.models import Document, Investment, Transaction

from .conftest import ago, client_for, fx, make, tx, val


def test_sign_up_refresh_and_logout(db):
    c = APIClient()
    r = c.post("/api/auth/register/", {"email": "New@Example.com", "password": "long-Pass-77"}, format="json")
    assert r.status_code == 201 and "refresh" not in r.data
    assert r.cookies["refresh_token"]["httponly"] and r.cookies["refresh_token"]["samesite"] == "Strict"
    assert User.objects.get().email == "new@example.com"
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
    assert c.get("/api/auth/me/").data["email"] == "new@example.com"
    c.credentials()
    assert c.post("/api/auth/refresh/").status_code == 200
    stolen = c.cookies["refresh_token"].value
    c.post("/api/auth/logout/")
    c.cookies["refresh_token"] = stolen
    assert c.post("/api/auth/refresh/").status_code == 401


def test_bad_sign_ups_and_logins(user):
    c = APIClient()
    assert c.post("/api/auth/register/", {"email": "A@example.com", "password": "long-Pass-77"}).status_code == 400
    assert c.post("/api/auth/register/", {"email": "c@example.com", "password": "12345"}).status_code == 400
    assert c.post("/api/auth/login/", {"email": "a@example.com", "password": "nope"}).status_code == 401
    assert c.post("/api/auth/login/", {"email": "A@example.com", "password": "pw-for-Tests-1"}).status_code == 200


def test_everything_needs_sign_in(db):
    for path in ("portfolios", "investments", "transactions", "valuations", "documents", "analytics/summary",
                 "analytics/history", "reports/portfolio", "notifications", "intelligence/health",
                 "intelligence/assistant", "market/status"):
        assert APIClient().get(f"/api/{path}/").status_code == 401, path


def test_users_cannot_reach_each_other(user, other, api):
    inv = make(other)
    t = tx(inv, 10, "contribution", 100)
    v = val(inv, 5, 110)
    doc = Document.objects.create(user=other, investment=inv, filename="x.pdf", size=1,
                                  file=SimpleUploadedFile("x.pdf", b"%PDF"))
    for path in (f"portfolios/{inv.portfolio_id}", f"investments/{inv.id}", f"investments/{inv.id}/position",
                 f"transactions/{t.id}", f"valuations/{v.id}", f"documents/{doc.id}",
                 f"documents/{doc.id}/download", f"reports/statement/{inv.id}"):
        assert api.get(f"/api/{path}/").status_code == 404, path
    for path in ("analytics/summary", "analytics/history", "reports/portfolio", "intelligence/health"):
        assert api.get(f"/api/{path}/?portfolio={inv.portfolio_id}").status_code == 404, path
    assert api.delete(f"/api/transactions/{t.id}/").status_code == 404
    assert api.get(f"/api/transactions/?investment={inv.id}").data == []
    for path, data in (
        ("transactions", {"type": "contribution", "date": ago(1), "amount": 5}),
        ("valuations", {"date": ago(1), "value": 5}),
    ):
        assert api.post(f"/api/{path}/", {"investment": inv.id, **data}).status_code == 400
    assert api.post("/api/investments/", {"portfolio": inv.portfolio_id, "name": "x", "asset_class": "mmf"}
                    ).status_code == 400
    assert api.post("/api/documents/", {"investment": inv.id, "file": SimpleUploadedFile("x.pdf", b"%PDF-1")}
                    ).status_code == 400
    mine = make(user)
    assert api.patch(f"/api/investments/{mine.id}/", {"portfolio": inv.portfolio_id}).status_code == 400


def test_create_investment_with_opening(user, api):
    pid = api.post("/api/portfolios/", {"name": "Main"}).data["id"]
    body = {"portfolio": pid, "name": "Shares", "asset_class": "stock_local", "method": "units",
            "opening": {"date": str(ago(5)), "amount": 1000}}
    assert api.post("/api/investments/", body, format="json").status_code == 400
    assert Investment.objects.count() == 0
    body["opening"]["quantity"] = 50
    r = api.post("/api/investments/", body, format="json")
    assert r.status_code == 201, r.data
    assert api.get("/api/analytics/summary/").data["value"] == 1000


def test_market_pricing_rules(user, api):
    pid = api.post("/api/portfolios/", {"name": "Main"}).data["id"]
    base = {"portfolio": pid, "name": "BTC", "asset_class": "crypto", "method": "units",
            "price_source": "market", "symbol": "bitcoin", "currency": "USD"}
    assert api.post("/api/investments/", base).status_code == 201
    for bad in ({"currency": "KES"}, {"symbol": ""}, {"symbol": "../x"}, {"method": "balance"},
                {"asset_class": "mmf"}):
        assert api.post("/api/investments/", {**base, **bad}).status_code == 400, bad


def test_history_can_never_go_negative(user, api):
    inv = make(user, asset_class="stock_local", method="units")
    buy = tx(inv, 30, "contribution", 1000, 10)
    sell = {"investment": inv.id, "type": "withdrawal", "date": str(ago(10)), "amount": 900}
    assert api.post("/api/transactions/", {**sell, "quantity": 11}, format="json").status_code == 400
    assert api.post("/api/transactions/", {**sell, "quantity": 5, "date": str(ago(40))}).status_code == 400
    assert Transaction.objects.count() == 1
    assert api.post("/api/transactions/", {**sell, "quantity": 8}, format="json").status_code == 201
    assert api.delete(f"/api/transactions/{buy.id}/").status_code == 400
    assert api.patch(f"/api/transactions/{buy.id}/", {"quantity": 5}).status_code == 400
    buy.refresh_from_db()
    assert buy.quantity == 10
    assert api.patch(f"/api/investments/{inv.id}/", {"method": "balance"}).status_code == 400


def test_future_dates_rejected(user, api):
    inv = make(user)
    body = {"investment": inv.id, "date": str(ago(-2))}
    assert api.post("/api/transactions/", {**body, "type": "contribution", "amount": 1}).status_code == 400
    assert api.post("/api/valuations/", {**body, "value": 1}).status_code == 400


def test_second_valuation_same_day_corrects_first(user, api):
    inv = make(user)
    for v in (100, 120):
        assert api.post("/api/valuations/", {"investment": inv.id, "date": str(ago(1)), "value": v}).status_code == 201
    assert [x["value"] for x in api.get(f"/api/valuations/?investment={inv.id}").data] == [120]


def test_currencies_convert_or_are_left_out(user, api):
    tx(make(user, "Local"), 10, "contribution", 1300)
    tx(make(user, "Dollar", currency="USD"), 10, "contribution", 10)
    s = api.get("/api/analytics/summary/").data
    assert s["value"] == 1300 and [u["name"] for u in s["unconverted"]] == ["Dollar"]
    fx("KES", 130)
    s = api.get("/api/analytics/summary/").data
    assert s["value"] == 2600 and s["unconverted"] == []
    assert sum(a["share"] for a in s["allocation"]["currency"]) == pytest.approx(1)


def test_history_and_period_returns(user, api):
    inv = make(user)
    tx(inv, 400, "contribution", 1000)
    val(inv, 1, 1200)
    h = api.get("/api/analytics/history/?months=24").data
    assert h["points"][-1]["value"] == 1200 and h["points"][0]["value"] == 1000
    assert h["points"][0]["return_pct"] == 0
    rows = api.get("/api/analytics/performance/?period=1y").data
    assert rows[0]["return_pct"] == pytest.approx(0.2) and not rows[0]["partial"]
    assert api.get("/api/analytics/performance/?period=9y").status_code == 400


def test_empty_account(api):
    assert api.get("/api/analytics/summary/").data["value"] == 0
    assert api.get("/api/analytics/history/").data["points"] == []
    assert api.get("/api/intelligence/health/").data["checks"] == []
    for kind in ("pdf", "xlsx"):
        assert api.get(f"/api/reports/portfolio/?type={kind}").status_code == 200


def test_documents(user, other, api):
    inv = make(user)
    f = SimpleUploadedFile("../../evil.pdf", b"%PDF-1.4 hello")
    r = api.post("/api/documents/", {"file": f, "investment": inv.id, "kind": "statement"})
    assert r.status_code == 201, r.data
    assert r.data["filename"] == "evil.pdf" and "file" not in r.data
    d = api.get(f"/api/documents/{r.data['id']}/download/")
    assert b"".join(d.streaming_content) == b"%PDF-1.4 hello"
    assert "attachment" in d["Content-Disposition"]
    for name, body in (("x.html", b"<script>"), ("x.pdf", b"<html>")):
        assert api.post("/api/documents/", {"file": SimpleUploadedFile(name, body)}).status_code == 400
    stored = Document.objects.get().file
    api.delete(f"/api/documents/{r.data['id']}/")
    assert not stored.storage.exists(stored.name)


def test_reports(user, api):
    inv = make(user, name="=HYPERLINK(1) <b>&")
    tx(inv, 10, "contribution", 1000, notes="=1+1")
    for path in ("portfolio/", f"statement/{inv.id}/"):
        assert api.get(f"/api/reports/{path}?type=pdf").content.startswith(b"%PDF")
        wb = openpyxl.load_workbook(io.BytesIO(api.get(f"/api/reports/{path}?type=xlsx").content))
        cells = [c for ws in wb for row in ws.iter_rows() for c in row]
        assert not [c for c in cells if c.data_type == "f"]
        assert 1000 in [c.value for c in cells]
    assert Decimal(1000) == Transaction.objects.get().amount
    assert client_for(user).get("/api/reports/portfolio/?type=exe").status_code == 400
