from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import api, reports

router = DefaultRouter()
router.register("portfolios", api.PortfolioViewSet, "portfolio")
router.register("investments", api.InvestmentViewSet, "investment")
router.register("transactions", api.TransactionViewSet, "transaction")
router.register("valuations", api.ValuationViewSet, "valuation")
router.register("documents", api.DocumentViewSet, "document")

urlpatterns = [
    path("meta/", api.MetaView.as_view()),
    path("analytics/summary/", api.SummaryView.as_view()),
    path("analytics/history/", api.HistoryView.as_view()),
    path("analytics/performance/", api.PerformanceView.as_view()),
    path("reports/portfolio/", reports.PortfolioReport.as_view()),
    path("reports/statement/<int:pk>/", reports.StatementReport.as_view()),
    path("", include(router.urls)),
]
