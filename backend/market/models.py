from django.db import models


class Quote(models.Model):
    """Daily closing price (or latest price, for today) with where and when it came from."""

    kind = models.CharField(max_length=10)  # crypto | stock
    symbol = models.CharField(max_length=80)
    currency = models.CharField(max_length=3)
    date = models.DateField()
    price = models.DecimalField(max_digits=24, decimal_places=10)
    source = models.CharField(max_length=40)
    fetched_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["date"]
        constraints = [
            models.UniqueConstraint(fields=["kind", "symbol", "currency", "date"], name="one_quote_per_day")
        ]


class FxRate(models.Model):
    """Units of `currency` per 1 USD."""

    currency = models.CharField(max_length=3)
    date = models.DateField()
    rate = models.DecimalField(max_digits=20, decimal_places=8)
    source = models.CharField(max_length=40)
    fetched_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["date"]
        constraints = [models.UniqueConstraint(fields=["currency", "date"], name="one_rate_per_day")]
