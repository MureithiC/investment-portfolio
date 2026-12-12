"""Consolidates a user's investments into one base currency.

All amounts, including past ones, are converted at the latest exchange rate, so returns
measure the investments themselves and exclude currency movements.
"""
from collections import defaultdict
from datetime import timedelta

from django.utils import timezone

from market.services import Converter, quotes_for

from .engine import ZERO, Records, external_flows, modified_dietz, month_ends, state_on, xirr
from .models import Investment

STALE_DAYS = 90
MIN_ANNUALISE_DAYS = 90


def today():
    return timezone.localdate()


class Book:
    """A snapshot of all records for a user (or one portfolio / investment)."""

    def __init__(self, user, portfolio_id=None, investment_id=None):
        qs = Investment.objects.filter(portfolio__user=user).select_related("portfolio")
        if portfolio_id:
            qs = qs.filter(portfolio_id=portfolio_id)
        if investment_id:
            qs = qs.filter(pk=investment_id)
        self.user = user
        self.base = user.base_currency
        self.today = today()
        self.investments = list(qs.prefetch_related("transactions", "valuations"))
        self.converter = Converter()
        quotes = quotes_for(self.investments)
        self.records = {
            i.id: Records(
                i.method,
                list(i.transactions.all()),
                [(v.date, v.value) for v in i.valuations.all()],
                quotes.get(i.id, []),
            )
            for i in self.investments
        }
        self.rates = {i.id: self.converter.rate(i.currency, self.base) for i in self.investments}
        self.states = {i.id: state_on(self.records[i.id], self.today) for i in self.investments}
        # Never add amounts in different currencies: without a rate, leave it out and say so.
        self.included = [i for i in self.investments if self.rates[i.id] is not None]
        self.excluded = [i for i in self.investments if self.rates[i.id] is None]

    def value_on(self, day, investments=None):
        return sum(
            (state_on(self.records[i.id], day).value * self.rates[i.id]
             for i in (self.included if investments is None else investments)), ZERO
        )

    def flows(self, start, end, investments=None):
        return [
            (d, f * self.rates[i.id])
            for i in (self.included if investments is None else investments)
            for d, f in external_flows(self.records[i.id].transactions, start, end)
        ]

    def period_return(self, start, end=None, investments=None):
        end = end or self.today
        return modified_dietz(
            self.value_on(start, investments), self.value_on(end, investments),
            self.flows(start, end, investments), start, end,
        )

    def first_date(self, investments=None):
        dates = [
            self.records[i.id].transactions[0].date
            for i in (self.included if investments is None else investments)
            if self.records[i.id].transactions
        ]
        return min(dates, default=None)

    def annualised(self, investments=None):
        first = self.first_date(investments)
        if not first or (self.today - first).days < MIN_ANNUALISE_DAYS:
            return None
        before = first - timedelta(days=1)
        flows = [(d, -f) for d, f in self.flows(before, self.today, investments)]
        return xirr(flows + [(self.today, self.value_on(self.today, investments))])

    def position(self, inv):
        s, rate = self.states[inv.id], self.rates[inv.id]
        in_base = (lambda x: x * rate) if rate is not None else (lambda x: None)
        has_activity = bool(self.records[inv.id].transactions)
        return {
            "id": inv.id,
            "name": inv.name,
            "portfolio": inv.portfolio_id,
            "portfolio_name": inv.portfolio.name,
            "asset_class": inv.asset_class,
            "asset_label": class_label(inv),
            "institution": inv.institution,
            "currency": inv.currency,
            "maturity_date": inv.maturity_date,
            "interest_rate": inv.interest_rate,
            "value": s.value,
            "units": s.units if inv.method == "units" else None,
            "price": s.price,
            "cost": s.cost,
            "contributed": s.contributed,
            "withdrawn": s.withdrawn,
            "income": s.income,
            "fees": s.fees,
            "realised": s.realised,
            "unrealised": s.unrealised,
            "total_gain": s.total_gain,
            "return_pct": ratio(s.total_gain, s.contributed),
            "annualised_pct": self.annualised([inv]) if rate is not None else None,
            "valued_on": s.valued_on,
            "valued_by": s.valued_by,
            "stale": self.is_stale(inv),
            "closed": has_activity and s.value == 0,
            "value_base": in_base(s.value),
            "total_gain_base": in_base(s.total_gain),
        }

    def is_stale(self, inv):
        s = self.states[inv.id]
        if s.value <= 0:
            return False
        since = s.valued_on or self.records[inv.id].transactions[0].date
        return (self.today - since).days > STALE_DAYS


def ratio(a, b):
    return float(a / b) if b else None


def class_label(inv):
    if inv.asset_class == "custom" and inv.custom_category:
        return inv.custom_category
    return inv.get_asset_class_display()


def allocation(book, key):
    groups = defaultdict(lambda: ZERO)
    for i in book.included:
        groups[key(i)] += book.states[i.id].value * book.rates[i.id]
    total = sum(groups.values(), ZERO)
    return [
        {"label": label, "value": v, "share": ratio(v, total)}
        for label, v in sorted(groups.items(), key=lambda kv: -kv[1]) if v > 0
    ]


def summary(book):
    def total(attr):
        return sum((getattr(book.states[i.id], attr) * book.rates[i.id] for i in book.included), ZERO)

    t = {k: total(k) for k in
         ("value", "cost", "contributed", "withdrawn", "income", "fees", "realised", "unrealised", "total_gain")}
    month_start = book.today.replace(day=1) - timedelta(days=1)
    year_start = book.today.replace(month=1, day=1) - timedelta(days=1)
    return {
        "currency": book.base,
        "as_of": book.today,
        **t,
        "return_pct": ratio(t["total_gain"], t["contributed"]),
        "annualised_pct": book.annualised(),
        "month_pct": book.period_return(month_start),
        "year_pct": book.period_return(year_start),
        "positions": [book.position(i) for i in book.investments],
        "allocation": {
            "asset_class": allocation(book, class_label),
            "institution": allocation(book, lambda i: i.institution or "Not specified"),
            "currency": allocation(book, lambda i: i.currency),
        },
        "unconverted": [{"id": i.id, "name": i.name, "currency": i.currency} for i in book.excluded],
    }


def history(book, months=12):
    first = book.first_date()
    if not first:
        return {"currency": book.base, "points": [], "annual": []}
    month = book.today.year * 12 + book.today.month - 1 - months
    window = book.today.replace(year=month // 12, month=month % 12 + 1, day=1)
    points, prev = [], None
    for day in month_ends(max(first, window), book.today):
        states = [(state_on(book.records[i.id], day), book.rates[i.id]) for i in book.included]
        value = sum((s.value * r for s, r in states), ZERO)
        # The first month has no opening balance, so start from the day before any money went in.
        start = prev or (first - timedelta(days=1) if first >= window else None)
        points.append({
            "date": day,
            "value": value,
            "net_invested": sum(((s.contributed - s.withdrawn) * r for s, r in states), ZERO),
            "return_pct": book.period_return(start, day) if start else None,
        })
        prev = day

    annual = []
    for year in range(first.year, book.today.year + 1):
        start = max(first - timedelta(days=1), book.today.replace(year=year, month=1, day=1) - timedelta(days=1))
        end = min(book.today, book.today.replace(year=year, month=12, day=31))
        annual.append({"year": year, "return_pct": book.period_return(start, end)})
    return {"currency": book.base, "points": points, "annual": annual}


PERIODS = {"1m": 30, "3m": 91, "6m": 182, "1y": 365}


def performance(book, period="1y"):
    """Return per investment over the period, best first. Younger holdings start at their first day."""
    rows = []
    for i in book.included:
        first = book.first_date([i])
        if not first:
            continue
        start = first - timedelta(days=1)
        partial = False
        if period in PERIODS:
            wanted = book.today - timedelta(days=PERIODS[period])
            partial = start > wanted
            start = max(start, wanted)
        r = book.period_return(start, investments=[i])
        if r is not None:
            rows.append({
                "id": i.id, "name": i.name, "asset_label": class_label(i),
                "return_pct": r, "since": start, "partial": partial,
            })
    return sorted(rows, key=lambda r: -r["return_pct"])
