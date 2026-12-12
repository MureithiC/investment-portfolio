from celery import shared_task

from . import services
from .providers import ProviderError

RETRY = dict(autoretry_for=(ProviderError,), retry_backoff=60, max_retries=3)


@shared_task(**RETRY)
def refresh_fx():
    services.refresh_fx()


@shared_task(**RETRY)
def refresh_crypto():
    services.refresh_crypto()


@shared_task
def refresh_stocks():
    services.refresh_stocks()


@shared_task(**RETRY)
def backfill(kind, symbol, currency):
    services.backfill(kind, symbol, currency)
