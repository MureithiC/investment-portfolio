import logging
from datetime import timedelta

from celery import shared_task

from accounts.models import User
from portfolio.analytics import Book

from .models import Notification

log = logging.getLogger(__name__)
MILESTONES = [m * 10**e for e in range(3, 12) for m in (1, 2.5, 5)]


def _notify(user, key, kind, title, body="", investment=None):
    _, created = Notification.objects.get_or_create(
        user=user, key=key, defaults={"kind": kind, "title": title[:200], "body": body, "investment": investment}
    )
    return created


def price_alerts(user, book):
    for i in book.investments:
        quotes = book.records[i.id].quotes
        if len(quotes) < 2 or book.states[i.id].units <= 0:
            continue
        (d0, p0, _), (d1, p1, source) = quotes[-2:]
        # Skip old quotes and gaps too long to call a single move.
        if (book.today - d1).days > 4 or (d1 - d0).days > 5:
            continue
        change = (p1 / p0 - 1) * 100
        limit = i.price_alert_pct or user.price_move_pct
        if abs(change) >= limit:
            way = "up" if change > 0 else "down"
            _notify(
                user, f"price:{i.id}:{d1}:{way}", "price", f"{i.name} is {way} {abs(change):.1f}%",
                f"From {i.currency} {p0:,.2f} on {d0} to {i.currency} {p1:,.2f} on {d1} ({source}).", i,
            )


def maturity_alerts(user, book):
    for i in book.investments:
        if not i.maturity_date or book.states[i.id].value <= 0:
            continue
        days = (i.maturity_date - book.today).days
        if days < 0:
            if days >= -30:
                _notify(user, f"maturity:{i.id}:{i.maturity_date}:past", "maturity", f"{i.name} has matured",
                        f"It matured on {i.maturity_date}. Record the payout or rollover.", i)
            continue
        # The most urgent stage reached, so a late start sends one reminder rather than three.
        stages = [s for s in {user.maturity_days, 7, 1} if days <= s and s <= user.maturity_days]
        if stages:
            when = "today" if days == 0 else "tomorrow" if days == 1 else f"in {days} days"
            _notify(user, f"maturity:{i.id}:{i.maturity_date}:{min(stages)}", "maturity",
                    f"{i.name} matures {when}", f"Maturity date: {i.maturity_date}.", i)


def performance_alerts(user, book):
    start, first = book.today - timedelta(days=30), book.first_date()
    if not first or first > start:
        return
    r = book.period_return(start)
    if r is not None and r * 100 <= -float(user.performance_drop_pct):
        _notify(user, f"performance:{book.today:%Y-%m}", "performance",
                f"Your investments are down {abs(r) * 100:.1f}% over 30 days",
                "This excludes deposits, withdrawals and currency movements.")


def milestone_alerts(user, book):
    total = book.value_on(book.today)
    reached = [m for m in MILESTONES if total >= m]
    if not reached:
        return
    top = int(reached[-1])
    _notify(user, f"milestone:{book.base}:{top}", "milestone", f"You passed {book.base} {top:,}",
            f"Your investments are now worth {book.base} {total:,.0f}.")


def run_for(user):
    book = Book(user)
    for name in ("price", "maturity", "performance", "milestone"):
        if getattr(user, f"{name}_alerts"):
            globals()[f"{name}_alerts"](user, book)


@shared_task
def run_alerts():
    for user in User.objects.filter(is_active=True):
        try:
            run_for(user)
        except Exception:  # one user's bad record must not silence everyone else's alerts
            log.exception("Alerts failed for user %s", user.pk)
