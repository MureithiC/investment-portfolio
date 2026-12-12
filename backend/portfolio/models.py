import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from accounts.models import CURRENCY_CHOICES

POSITIVE = MinValueValidator(0)


class Portfolio(models.Model):
    class Category(models.TextChoices):
        GENERAL = "general", "General"
        RETIREMENT = "retirement", "Retirement"
        EDUCATION = "education", "Education"
        EMERGENCY = "emergency", "Emergency fund"
        GROWTH = "growth", "Long-term growth"
        INCOME = "income", "Income"
        OTHER = "other", "Other"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="portfolios")
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=20, choices=Category, default=Category.GENERAL)
    description = models.TextField(blank=True, max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "id"]
        constraints = [models.UniqueConstraint(fields=["user", "name"], name="unique_portfolio_name")]


class AssetClass(models.TextChoices):
    MMF = "mmf", "Money market fund"
    SACCO = "sacco", "SACCO"
    TBILL = "tbill", "Treasury bill"
    TBOND = "tbond", "Treasury bond"
    STOCK_LOCAL = "stock_local", "Local stock"
    STOCK_INTL = "stock_intl", "International stock"
    CRYPTO = "crypto", "Cryptocurrency"
    FIXED_DEPOSIT = "fixed_deposit", "Fixed deposit"
    REAL_ESTATE = "real_estate", "Real estate"
    PENSION = "pension", "Pension / retirement"
    BUSINESS = "business", "Business"
    CUSTOM = "custom", "Custom"


class Investment(models.Model):
    class Method(models.TextChoices):
        BALANCE = "balance", "Balance"  # worth whatever the latest statement says
        UNITS = "units", "Units x price"  # worth quantity held times latest price

    class PriceSource(models.TextChoices):
        MANUAL = "manual", "Entered by you"
        MARKET = "market", "Market data"

    portfolio = models.ForeignKey(Portfolio, on_delete=models.CASCADE, related_name="investments")
    name = models.CharField(max_length=160)
    asset_class = models.CharField(max_length=20, choices=AssetClass)
    custom_category = models.CharField(max_length=80, blank=True)
    institution = models.CharField(max_length=120, blank=True)
    currency = models.CharField(max_length=3, choices=CURRENCY_CHOICES, default="KES")
    method = models.CharField(max_length=10, choices=Method, default=Method.BALANCE)
    price_source = models.CharField(max_length=10, choices=PriceSource, default=PriceSource.MANUAL)
    symbol = models.CharField(max_length=80, blank=True)  # CoinGecko id or US ticker
    interest_rate = models.DecimalField(
        max_digits=6, decimal_places=3, null=True, blank=True, validators=[POSITIVE, MaxValueValidator(200)]
    )
    maturity_date = models.DateField(null=True, blank=True)
    price_alert_pct = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(100)]
    )
    notes = models.TextField(blank=True, max_length=4000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "id"]

    @property
    def market_kind(self):
        if self.price_source != self.PriceSource.MARKET:
            return None
        return "crypto" if self.asset_class == AssetClass.CRYPTO else "stock"


class Transaction(models.Model):
    class Type(models.TextChoices):
        CONTRIBUTION = "contribution", "Contribution"
        WITHDRAWAL = "withdrawal", "Withdrawal"
        DIVIDEND = "dividend", "Dividend"
        INTEREST = "interest", "Interest"
        FEE = "fee", "Fee"

    investment = models.ForeignKey(Investment, on_delete=models.CASCADE, related_name="transactions")
    type = models.CharField(max_length=20, choices=Type)
    date = models.DateField()
    amount = models.DecimalField(max_digits=20, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    quantity = models.DecimalField(
        max_digits=28, decimal_places=10, null=True, blank=True, validators=[MinValueValidator(Decimal("0.0000000001"))]
    )
    reinvested = models.BooleanField(default=False)
    notes = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-id"]
        indexes = [models.Index(fields=["investment", "date"])]


class Valuation(models.Model):
    """What an investment was worth at the close of `date`, entered by the user.

    Balance investments: the total value. Unit investments: the price of one unit.
    """

    class Source(models.TextChoices):
        MANUAL = "manual", "My estimate"
        STATEMENT = "statement", "Statement"
        APPRAISAL = "appraisal", "Professional valuation"

    investment = models.ForeignKey(Investment, on_delete=models.CASCADE, related_name="valuations")
    date = models.DateField()
    value = models.DecimalField(max_digits=24, decimal_places=8, validators=[POSITIVE])
    source = models.CharField(max_length=20, choices=Source, default=Source.MANUAL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-id"]
        constraints = [models.UniqueConstraint(fields=["investment", "date"], name="one_valuation_per_day")]


def document_path(instance, filename):
    # The user's filename is kept in the database only, never used as a path.
    return f"documents/{instance.user_id}/{uuid.uuid4().hex}"


class Document(models.Model):
    class Kind(models.TextChoices):
        STATEMENT = "statement", "Statement"
        RECEIPT = "receipt", "Receipt"
        CERTIFICATE = "certificate", "Certificate / contract"
        OTHER = "other", "Other"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="documents")
    investment = models.ForeignKey(
        Investment, on_delete=models.SET_NULL, null=True, blank=True, related_name="documents"
    )
    transaction = models.ForeignKey(
        Transaction, on_delete=models.SET_NULL, null=True, blank=True, related_name="documents"
    )
    kind = models.CharField(max_length=20, choices=Kind, default=Kind.STATEMENT)
    title = models.CharField(max_length=200, blank=True)
    file = models.FileField(upload_to=document_path)
    filename = models.CharField(max_length=255)
    size = models.PositiveIntegerField()
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]
