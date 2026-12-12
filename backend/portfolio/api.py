from pathlib import PurePath

from django.conf import settings
from django.db import transaction as db
from django.http import FileResponse
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import CURRENCIES
from market.providers import CRYPTO_CURRENCIES, STOCK_CURRENCIES
from market.tasks import backfill

from . import analytics
from .engine import OversoldError, Records, state_on
from .models import AssetClass, Document, Investment, Portfolio, Transaction, Valuation

FILE_TYPES = {
    ".pdf": b"%PDF", ".png": b"\x89PNG", ".jpg": b"\xff\xd8\xff", ".jpeg": b"\xff\xd8\xff",
    ".xlsx": b"PK\x03\x04", ".docx": b"PK\x03\x04", ".csv": None,
}


def int_param(request, name):
    raw = request.query_params.get(name)
    if not raw:
        return None
    if not raw.isdigit() or len(raw) > 15:
        raise ValidationError({name: "Must be a number."})
    return int(raw)


def book_for(request):
    pid = int_param(request, "portfolio")
    if pid and not request.user.portfolios.filter(pk=pid).exists():
        raise NotFound("Portfolio not found.")
    return analytics.Book(request.user, portfolio_id=pid)


class Owned(serializers.PrimaryKeyRelatedField):
    """A related record that must belong to the signed-in user."""

    def __init__(self, path="", **kw):
        self.path = path
        super().__init__(**kw)

    def get_queryset(self):
        return super().get_queryset().filter(**{self.path: self.context["request"].user})


def not_future(value):
    if value > analytics.today():
        raise ValidationError("The date cannot be in the future.")
    return value


class PortfolioSerializer(serializers.ModelSerializer):
    class Meta:
        model = Portfolio
        fields = ["id", "name", "category", "description", "created_at"]

    def validate_name(self, value):
        qs = Portfolio.objects.filter(user=self.context["request"].user, name=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("You already have a portfolio with this name.")
        return value


class TransactionSerializer(serializers.ModelSerializer):
    investment = Owned(path="portfolio__user", queryset=Investment.objects.all())
    investment_name = serializers.CharField(source="investment.name", read_only=True)
    currency = serializers.CharField(source="investment.currency", read_only=True)

    class Meta:
        model = Transaction
        fields = ["id", "investment", "investment_name", "currency", "type", "date", "amount",
                  "quantity", "reinvested", "notes"]

    def validate_date(self, value):
        return not_future(value)

    def validate_investment(self, value):
        if self.instance and self.instance.investment_id != value.pk:
            raise ValidationError("A transaction cannot be moved to another investment.")
        return value

    def validate(self, data):
        def get(k):
            return data.get(k, getattr(self.instance, k, None))

        if get("type") not in ("dividend", "interest"):
            data["reinvested"] = False
        needs_units = get("type") in ("contribution", "withdrawal") or data.get("reinvested", get("reinvested"))
        if get("investment").method != "units" or not needs_units:
            data["quantity"] = None
        elif not get("quantity"):
            raise ValidationError({"quantity": "Enter how many units this involved."})
        return data


class OpeningSerializer(serializers.Serializer):
    date = serializers.DateField(validators=[not_future])
    amount = serializers.DecimalField(max_digits=20, decimal_places=2, min_value=0)
    quantity = serializers.DecimalField(max_digits=28, decimal_places=10, required=False, allow_null=True)


class InvestmentSerializer(serializers.ModelSerializer):
    portfolio = Owned(path="user", queryset=Portfolio.objects.all())
    opening = OpeningSerializer(write_only=True, required=False, allow_null=True)

    class Meta:
        model = Investment
        fields = [
            "id", "portfolio", "name", "asset_class", "custom_category", "institution", "currency", "method",
            "price_source", "symbol", "interest_rate", "maturity_date", "price_alert_pct", "notes", "opening",
        ]

    def validate(self, data):
        def get(k):
            return data.get(k, getattr(self.instance, k, None) if self.instance else
                            Investment._meta.get_field(k).get_default())

        if self.instance:
            data.pop("opening", None)
            if self.instance.transactions.exists():
                for k in ("method", "currency"):
                    if get(k) != getattr(self.instance, k):
                        raise ValidationError({k: "This cannot change once transactions are recorded."})
        if get("asset_class") == "custom" and not get("custom_category"):
            raise ValidationError({"custom_category": "Name the custom category."})
        if get("price_source") == "market":
            crypto = get("asset_class") == "crypto"
            if get("asset_class") not in ("crypto", "stock_intl"):
                raise ValidationError({"price_source": "Automatic prices cover cryptocurrency and US-listed stocks."})
            if get("method") != "units":
                raise ValidationError({"method": "Automatic prices need an investment tracked in units."})
            symbol = (get("symbol") or "").strip()
            if not symbol or not all(c.isalnum() or c in "-._" for c in symbol):
                raise ValidationError({"symbol": "Enter a valid symbol."})
            data["symbol"] = symbol.lower() if crypto else symbol.upper()
            allowed = CRYPTO_CURRENCIES if crypto else STOCK_CURRENCIES
            if get("currency") not in allowed:
                raise ValidationError({"currency": f"Automatic prices come in {' or '.join(sorted(allowed))}."})
        opening = data.get("opening")
        if opening:
            if opening["amount"] <= 0:
                raise ValidationError({"opening": "The opening amount must be more than zero."})
            if get("method") == "units" and not (opening.get("quantity") or 0) > 0:
                raise ValidationError({"opening": "Enter how many units you bought."})
        return data

    @db.atomic
    def create(self, data):
        opening = data.pop("opening", None)
        inv = super().create(data)
        if opening:
            Transaction.objects.create(
                investment=inv, type="contribution", date=opening["date"], amount=opening["amount"],
                quantity=opening.get("quantity") if inv.method == "units" else None, notes="Initial investment",
            )
        return inv


class ValuationSerializer(serializers.ModelSerializer):
    investment = Owned(path="portfolio__user", queryset=Investment.objects.all())

    class Meta:
        model = Valuation
        fields = ["id", "investment", "date", "value", "source"]
        validators = []

    def validate_date(self, value):
        return not_future(value)

    def create(self, data):
        # A second value for the same day corrects the first.
        obj, _ = Valuation.objects.update_or_create(
            investment=data.pop("investment"), date=data.pop("date"), defaults=data
        )
        return obj


class DocumentSerializer(serializers.ModelSerializer):
    investment = Owned(path="portfolio__user", queryset=Investment.objects.all(), required=False, allow_null=True)
    transaction = Owned(
        path="investment__portfolio__user", queryset=Transaction.objects.all(), required=False, allow_null=True
    )
    investment_name = serializers.CharField(source="investment.name", read_only=True, default=None)
    file = serializers.FileField(write_only=True)

    class Meta:
        model = Document
        fields = ["id", "investment", "investment_name", "transaction", "kind", "title", "file", "filename",
                  "size", "uploaded_at"]
        read_only_fields = ["filename", "size"]

    def validate_file(self, f):
        if f.size > settings.MAX_DOCUMENT_BYTES:
            raise ValidationError("Files can be up to 10 MB.")
        ext = PurePath(f.name).suffix.lower()
        if ext not in FILE_TYPES:
            raise ValidationError("Upload a PDF, image, Excel, Word or CSV file.")
        head = f.read(8)
        f.seek(0)
        if FILE_TYPES[ext] and not head.startswith(FILE_TYPES[ext]):
            raise ValidationError(f"This does not look like a real {ext} file.")
        return f

    def validate(self, data):
        t = data.get("transaction")
        if t:
            if data.get("investment") and data["investment"].pk != t.investment_id:
                raise ValidationError({"transaction": "This transaction belongs to another investment."})
            data["investment"] = t.investment
        return data

    def create(self, data):
        f = data["file"]
        return super().create({**data, "filename": PurePath(f.name).name[:255], "size": f.size,
                               "user": self.context["request"].user})


class PortfolioViewSet(viewsets.ModelViewSet):
    serializer_class = PortfolioSerializer

    def get_queryset(self):
        return self.request.user.portfolios.all()

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class InvestmentViewSet(viewsets.ModelViewSet):
    serializer_class = InvestmentSerializer

    def get_queryset(self):
        return Investment.objects.filter(portfolio__user=self.request.user)

    def _save(self, serializer):
        inv = serializer.save()
        if inv.market_kind:
            args = (inv.market_kind, inv.symbol, inv.currency)
            db.on_commit(lambda: backfill.delay(*args))

    perform_create = perform_update = _save

    @action(detail=True)
    def position(self, request, pk=None):
        inv = self.get_object()
        book = analytics.Book(request.user, investment_id=inv.id)
        points = analytics.history(book, 24)["points"]
        return Response({**book.position(book.investments[0]), "base_currency": book.base, "points": points})


class RecordViewSet(viewsets.ModelViewSet):
    """Transactions and valuations: filterable by investment, and checked against the whole history."""

    def get_queryset(self):
        qs = self.model.objects.filter(investment__portfolio__user=self.request.user).select_related("investment")
        inv = int_param(self.request, "investment")
        return qs.filter(investment_id=inv) if inv else qs

    def _checked(self, investment_id, change):
        """Apply a change, then replay the history; undo if units would ever go negative."""
        with db.atomic():
            inv = Investment.objects.select_for_update().get(pk=investment_id)
            change()
            try:
                state_on(Records(inv.method, list(inv.transactions.all()), []), analytics.today())
            except OversoldError as e:
                raise ValidationError({"quantity": str(e)})

    def perform_create(self, serializer):
        self._checked(serializer.validated_data["investment"].pk, serializer.save)

    def perform_update(self, serializer):
        self._checked(serializer.instance.investment_id, serializer.save)

    def perform_destroy(self, instance):
        self._checked(instance.investment_id, instance.delete)


class TransactionViewSet(RecordViewSet):
    serializer_class = TransactionSerializer
    model = Transaction


class ValuationViewSet(RecordViewSet):
    serializer_class = ValuationSerializer
    model = Valuation
    http_method_names = ["get", "post", "delete"]


class DocumentViewSet(viewsets.ModelViewSet):
    serializer_class = DocumentSerializer
    parser_classes = [MultiPartParser, FormParser]
    http_method_names = ["get", "post", "delete"]

    def get_queryset(self):
        qs = self.request.user.documents.select_related("investment")
        inv = int_param(self.request, "investment")
        return qs.filter(investment_id=inv) if inv else qs

    def perform_destroy(self, instance):
        stored = instance.file
        instance.delete()
        stored.delete(save=False)

    @action(detail=True)
    def download(self, request, pk=None):
        doc = self.get_object()
        response = FileResponse(doc.file.open("rb"), as_attachment=True, filename=doc.filename,
                                content_type="application/octet-stream")
        response["X-Content-Type-Options"] = "nosniff"
        return response


class SummaryView(APIView):
    def get(self, request):
        return Response(analytics.summary(book_for(request)))


class HistoryView(APIView):
    def get(self, request):
        return Response(analytics.history(book_for(request), min(int_param(request, "months") or 12, 120)))


class PerformanceView(APIView):
    def get(self, request):
        period = request.query_params.get("period", "1y")
        if period not in {*analytics.PERIODS, "all"}:
            raise ValidationError({"period": "Use 1m, 3m, 6m, 1y or all."})
        return Response(analytics.performance(book_for(request), period))


class MetaView(APIView):
    def get(self, request):
        def options(choices):
            return [{"value": v, "label": str(label)} for v, label in choices]

        return Response({
            "currencies": CURRENCIES,
            "asset_classes": options(AssetClass.choices),
            "portfolio_categories": options(Portfolio.Category.choices),
            "transaction_types": options(Transaction.Type.choices),
            "valuation_sources": options(Valuation.Source.choices),
            "document_kinds": options(Document.Kind.choices),
        })
