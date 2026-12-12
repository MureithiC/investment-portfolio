"""Rule-based observations. Every one states the numbers it is based on."""
from portfolio.analytics import allocation, class_label, performance, ratio

VOLATILE = {"stock_local", "stock_intl", "crypto"}
ILLIQUID = {"real_estate", "business", "pension"}


def day(d):
    return f"{d.day} {d:%b %Y}"


def pct(x):
    return f"{x * 100:.0f}%"


def health(book):
    total = book.value_on(book.today)
    if total <= 0:
        return {"total": 0, "checks": [], "insights": [], "effective_holdings": None, "performance": []}

    limit = float(book.user.concentration_pct) / 100
    held = [i for i in book.included if book.states[i.id].value > 0]
    share = {i.id: ratio(book.states[i.id].value * book.rates[i.id], total) for i in held}
    by_class = allocation(book, class_label)
    by_inst = allocation(book, lambda i: i.institution or "Not specified")
    effective = 1 / sum(s * s for s in share.values())

    checks = []

    def concentration(name, label, value):
        checks.append({
            "name": name, "status": "warning" if value > limit else "good",
            "value": value, "limit": limit, "detail": f"{label} holds {pct(value)} of your money.",
        })

    top = max(held, key=lambda i: share[i.id])
    concentration("Largest investment", top.name, share[top.id])
    concentration("Largest asset class", by_class[0]["label"], by_class[0]["share"])
    named = [g for g in by_inst if g["label"] != "Not specified"]
    if named:
        concentration("Largest institution", named[0]["label"], named[0]["share"])

    def exposure(name, test, text):
        checks.append({"name": name, "status": "info", "limit": None,
                       "value": sum(share[i.id] for i in held if test(i)), "detail": text})

    exposure("Price-volatile assets", lambda i: i.asset_class in VOLATILE,
             "Stocks and cryptocurrency, whose prices can move sharply.")
    exposure("Hard to sell quickly", lambda i: i.asset_class in ILLIQUID,
             "Real estate, business stakes and pensions.")
    exposure("Foreign currency", lambda i: i.currency != book.base,
             f"Held in a currency other than {book.base}.")

    insights = []

    def add(severity, title, detail, inv=None):
        insights.append({"severity": severity, "title": title, "detail": detail, "investment": inv and inv.id})

    for c in checks:
        if c["status"] == "warning":
            add("warning", f"{c['name']} is above your {pct(limit)} limit", c["detail"])
    for i in held:
        if i.maturity_date:
            days = (i.maturity_date - book.today).days
            if days < 0:
                add("warning", f"{i.name} is past its maturity date",
                    f"It matured on {day(i.maturity_date)} but still shows a balance. Record the payout or rollover.", i)
            elif days <= book.user.maturity_days:
                add("info", f"{i.name} matures in {days} days", f"Maturity date: {day(i.maturity_date)}.", i)
        if book.is_stale(i):
            since = book.states[i.id].valued_on
            add("info", f"{i.name} needs a fresh value",
                f"Its value was last set on {day(since)}, so totals and returns may be out of date." if since else
                "You have not recorded a value yet, so it is counted at what you paid.", i)

    rows = performance(book, "1y")
    full = [r for r in rows if not r["partial"]]
    by_id = {i.id: i for i in held}
    if rows:
        best, worst = rows[0], rows[-1]
        if best["return_pct"] > 0:
            add("good", f"{best['name']} has performed best",
                f"{best['return_pct'] * 100:+.1f}% since {day(best['since'])}.", by_id.get(best["id"]))
        if len(rows) > 1 and worst["return_pct"] < 0:
            add("warning", f"{worst['name']} has lost value",
                f"{worst['return_pct'] * 100:+.1f}% since {day(worst['since'])}.", by_id.get(worst["id"]))
    # Only compare investments held for the whole year.
    if len(full) >= 3:
        mid = sorted(r["return_pct"] for r in full)[len(full) // 2]
        for r in full:
            if 0 <= r["return_pct"] < mid - 0.05:
                add("info", f"{r['name']} trails your other investments",
                    f"{r['return_pct'] * 100:+.1f}% over a year, against a middle return of {mid * 100:+.1f}%.", by_id.get(r["id"]))

    order = {"warning": 0, "info": 1, "good": 2}
    insights.sort(key=lambda x: order[x["severity"]])
    return {"total": total, "currency": book.base, "holdings": len(held), "effective_holdings": effective,
            "checks": checks, "insights": insights, "performance": rows}
