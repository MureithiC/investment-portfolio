"""The money maths. Pure functions over an investment's records; no database access.

Definitions (all in the investment's own currency):

    cost            what the part you still hold cost you (average cost)
    unrealised      value - cost
    realised        withdrawal proceeds - cost of the part withdrawn
    income          dividends and interest, whether paid out or reinvested
    total gain      unrealised + realised + income - fees
                    == value + withdrawn + income paid out - contributed - fees

Fees are money paid on top of the investment. A charge already reflected in a lower
statement balance must not also be recorded as a fee.
"""
from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

ZERO = Decimal(0)
ORDER = {"contribution": 0, "interest": 1, "dividend": 1, "fee": 2, "withdrawal": 3}


class OversoldError(ValueError):
    pass


@dataclass
class Records:
    """Everything needed to value one investment on any date."""

    method: str
    transactions: list
    valuations: list  # (date, value)
    quotes: list = field(default_factory=list)  # (date, price, source), ascending

    def __post_init__(self):
        self.transactions = sorted(self.transactions, key=lambda t: (t.date, ORDER[t.type], t.id or 0))
        self.valuations = sorted(self.valuations)
        self._quote_dates = [q[0] for q in self.quotes]

    def quote_on(self, day):
        i = bisect_right(self._quote_dates, day)
        return self.quotes[i - 1] if i else None


@dataclass
class State:
    value: Decimal = ZERO
    units: Decimal = ZERO
    cost: Decimal = ZERO
    contributed: Decimal = ZERO
    withdrawn: Decimal = ZERO
    income_paid: Decimal = ZERO
    income_reinvested: Decimal = ZERO
    fees: Decimal = ZERO
    realised: Decimal = ZERO
    price: Decimal | None = None
    valued_on: date | None = None
    valued_by: str = "cost"

    @property
    def income(self):
        return self.income_paid + self.income_reinvested

    @property
    def unrealised(self):
        return self.value - self.cost

    @property
    def total_gain(self):
        return self.unrealised + self.realised + self.income - self.fees


def state_on(rec: Records, day: date) -> State:
    s = State()
    units_based = rec.method == "units"
    valuations = iter([v for v in rec.valuations if v[0] <= day])
    pending = next(valuations, None)

    for t in rec.transactions:
        if t.date > day:
            break
        # A valuation is a closing figure, so it takes effect after that day's transactions.
        while not units_based and pending and pending[0] < t.date:
            s.value, s.valued_on, s.valued_by = pending[1], pending[0], "manual"
            pending = next(valuations, None)
        _apply(s, t, units_based)

    if units_based:
        _price(s, rec, day)
    else:
        while pending:
            s.value, s.valued_on, s.valued_by = pending[1], pending[0], "manual"
            pending = next(valuations, None)
    return s


def _apply(s, t, units_based):
    qty = t.quantity or ZERO
    if t.type == "contribution":
        s.contributed += t.amount
        s.cost += t.amount
        s.value += t.amount
        s.units += qty
    elif t.type in ("dividend", "interest"):
        if t.reinvested:
            s.income_reinvested += t.amount
            s.cost += t.amount
            s.value += t.amount
            s.units += qty
        else:
            s.income_paid += t.amount
    elif t.type == "fee":
        s.fees += t.amount
    elif t.type == "withdrawal":
        held, taken = (s.units, qty) if units_based else (s.value, t.amount)
        if units_based and taken > held:
            raise OversoldError(
                f"On {t.date} you would be withdrawing {taken.normalize():f} units "
                f"but only hold {held.normalize():f}."
            )
        share = min(Decimal(1), taken / held) if held > 0 else Decimal(1)
        removed = s.cost * share
        s.realised += t.amount - removed
        s.cost -= removed
        s.withdrawn += t.amount
        s.units -= qty
        s.value = max(ZERO, s.value - t.amount)


def _price(s, rec, day):
    """Latest known unit price; on the same day market beats manual beats purchase price."""
    candidates = []
    for t in rec.transactions:
        if t.date <= day and t.quantity:
            candidates.append((t.date, 0, t.amount / t.quantity, "cost"))
    for d, price in rec.valuations:
        if d <= day:
            candidates.append((d, 1, price, "manual"))
    quote = rec.quote_on(day)
    if quote:
        candidates.append((quote[0], 2, quote[1], quote[2]))
    if not candidates:
        s.value = ZERO
        return
    s.valued_on, _, s.price, s.valued_by = max(candidates, key=lambda c: c[:2])
    s.value = s.units * s.price


def external_flows(transactions, start, end):
    """(date, net cash put in) for start < date <= end. Cash taken out is negative."""
    sign = {"contribution": 1, "fee": 1, "withdrawal": -1}
    for t in transactions:
        if start < t.date <= end:
            if t.type in sign:
                yield t.date, t.amount * sign[t.type]
            elif not t.reinvested:
                yield t.date, -t.amount


def modified_dietz(v0, v1, flows, start, end):
    """Return over a period with deposits and withdrawals weighted by time invested."""
    days = (end - start).days
    if days <= 0:
        return None
    flows = list(flows)
    gain = v1 - v0 - sum((f for _, f in flows), ZERO)
    capital = v0 + sum((f * (end - d).days / days for d, f in flows), ZERO)
    return float(gain / capital) if capital > 0 else None


def xirr(flows):
    """Annualised money-weighted return. flows: (date, amount), money out of pocket negative."""
    flows = [(d, float(a)) for d, a in flows if a]
    if not any(a < 0 for _, a in flows) or not any(a > 0 for _, a in flows):
        return None
    t0 = min(d for d, _ in flows)

    def npv(rate):
        return sum(a / (1 + rate) ** ((d - t0).days / 365) for d, a in flows)

    lo, hi = -0.9999, 100.0
    f_lo, f_hi = npv(lo), npv(hi)
    if f_lo * f_hi > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        f_mid = npv(mid)
        if f_lo * f_mid <= 0:
            hi = mid
        else:
            lo, f_lo = mid, f_mid
        if hi - lo < 1e-9:
            break
    return (lo + hi) / 2


def month_ends(start, end):
    """Last day of each month in [start, end), then end itself."""
    out, d = [], start.replace(day=1)
    while True:
        nxt = (d + timedelta(days=32)).replace(day=1)
        last = nxt - timedelta(days=1)
        if last >= end:
            return out + [end]
        if last >= start:
            out.append(last)
        d = nxt
