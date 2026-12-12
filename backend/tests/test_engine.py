from datetime import date
from decimal import Decimal as D
from types import SimpleNamespace

import pytest

from portfolio.engine import OversoldError, Records, modified_dietz, month_ends, state_on, xirr

END = date(2025, 12, 31)


def t(day, kind, amount, qty=None, reinvested=False, id=0):
    return SimpleNamespace(date=day, type=kind, amount=D(amount), quantity=qty and D(qty), reinvested=reinvested, id=id)


def check_identity(s):
    cash = s.value + s.withdrawn + s.income_paid - s.contributed - s.fees
    assert s.total_gain == pytest.approx(cash)


def test_balance_uses_statement_then_adds_later_flows():
    s = state_on(Records("balance", [
        t(date(2025, 1, 1), "contribution", 1000), t(date(2025, 3, 1), "contribution", 500),
    ], [(date(2025, 2, 1), D(1100))]), END)
    assert (s.value, s.cost, s.total_gain) == (1600, 1500, 100)
    check_identity(s)


def test_valuation_is_the_closing_figure_for_its_day():
    d = date(2025, 2, 1)
    s = state_on(Records("balance", [
        t(date(2025, 1, 1), "contribution", 1000), t(d, "contribution", 500)], [(d, D(1600))]), END)
    assert s.value == 1600


def test_partial_withdrawal_splits_cost_in_proportion():
    s = state_on(Records("balance", [
        t(date(2025, 1, 1), "contribution", 1000), t(date(2025, 6, 1), "withdrawal", 600)],
        [(date(2025, 5, 1), D(1200))]), END)
    assert (s.value, s.cost, s.realised, s.unrealised) == (600, 500, 100, 100)
    check_identity(s)


def test_reinvested_interest_is_income_not_contribution():
    s = state_on(Records("balance", [
        t(date(2025, 1, 1), "contribution", 1000), t(date(2025, 2, 1), "interest", 50, reinvested=True),
        t(date(2025, 3, 1), "interest", 20), t(date(2025, 3, 2), "fee", 5)], []), END)
    assert (s.value, s.contributed, s.income, s.unrealised, s.total_gain) == (1050, 1000, 70, 0, 65)
    check_identity(s)


def test_units_average_cost_and_latest_price():
    rec = Records("units", [
        t(date(2025, 1, 1), "contribution", 1000, 10), t(date(2025, 2, 1), "contribution", 2000, 10),
        t(date(2025, 3, 1), "withdrawal", 1000, 5)],
        [(date(2025, 4, 1), D(220))], [(date(2025, 5, 1), D(250), "X")])
    s = state_on(rec, END)
    assert (s.units, s.cost, s.realised, s.value, s.valued_by) == (15, 2250, 250, 3750, "X")
    check_identity(s)
    # History uses only what was known at the time.
    assert state_on(rec, date(2025, 4, 15)).price == 220
    assert state_on(rec, date(2025, 1, 15)).value == 1000


def test_cannot_sell_more_units_than_held():
    with pytest.raises(OversoldError):
        state_on(Records("units", [
            t(date(2025, 1, 1), "contribution", 100, 1), t(date(2025, 1, 2), "withdrawal", 300, 2)], []), END)


def test_full_exit_leaves_no_cost():
    s = state_on(Records("balance", [
        t(date(2025, 1, 1), "contribution", 1000), t(date(2025, 6, 1), "withdrawal", 1080)], []), END)
    assert (s.value, s.cost, s.realised, s.total_gain) == (0, 0, 80, 80)


def test_dietz_ignores_deposits():
    start, end = date(2025, 1, 1), date(2025, 1, 31)
    assert modified_dietz(D(100), D(200), [(date(2025, 1, 16), D(100))], start, end) == 0
    assert modified_dietz(D(100), D(110), [], start, end) == pytest.approx(0.10)
    assert modified_dietz(D(0), D(0), [], start, end) is None


def test_xirr():
    assert xirr([(date(2024, 1, 1), -1000), (date(2024, 12, 31), 1100)]) == pytest.approx(0.10, abs=1e-4)
    assert xirr([(date(2024, 1, 1), -1000), (date(2024, 12, 31), 500)]) == pytest.approx(-0.5, abs=1e-4)
    assert xirr([(date(2024, 1, 1), -1000)]) is None


def test_month_ends():
    assert month_ends(date(2025, 1, 15), date(2025, 3, 10)) == [
        date(2025, 1, 31), date(2025, 2, 28), date(2025, 3, 10)]
    assert month_ends(date(2025, 1, 1), date(2025, 1, 31)) == [date(2025, 1, 31)]
