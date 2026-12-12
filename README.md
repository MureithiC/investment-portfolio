# Portfolio

Tracks personal investments across institutions: money market funds, SACCOs, treasury bills and bonds, stocks,
crypto, fixed deposits, property, pensions, businesses and custom types. It records and analyses; it never
moves money.

## Run it

Needs only Docker.

```bash
docker compose up -d --build
```

Open http://localhost:5183 and create an account, or load a demo account with invented holdings:

```bash
docker compose exec api python manage.py seed_demo
```

The demo email and password are at the top of `backend/portfolio/management/commands/seed_demo.py`.

Optional keys (AI assistant, US stock prices) are described in `.env.example`. Copy it to `.env`, fill in what you
want, then run `docker compose up -d` again.

## Test it

```bash
docker compose exec api pytest
```

The browser test needs Node 22: `cd frontend && npm ci && npx playwright install chromium && npm run e2e`.

## How it fits together

| Part | Where |
|---|---|
| Money maths: cost, gains, returns | `backend/portfolio/engine.py` |
| Consolidation, history, performance | `backend/portfolio/analytics.py` |
| Market data providers and refresh | `backend/market/` |
| Alerts (hourly) | `backend/notifications/tasks.py` |
| Insights, simulator, assistant | `backend/intelligence/` |
| Web app | `frontend/src/` |

Services: Django API, Celery worker and scheduler, PostgreSQL, Redis, and the Vite dev server.

## Rules worth knowing

- A recorded value is a **closing** figure: it already includes that day's deposits and withdrawals.
- Gains use **average cost**. Total gain = unrealised + realised + income - fees.
- Period returns use Modified Dietz, so deposits don't count as growth. Annualised return is XIRR, shown after 90 days.
- Everything is converted at the **latest** exchange rate, so returns exclude currency movements.
- An investment with no exchange rate is left out of totals, and the app says so.
- Fixed-rate products do not accrue interest by themselves; record interest or update the value.

## Market data

| Data | Provider | Schedule |
|---|---|---|
| Crypto | CoinGecko | 30 minutes |
| Exchange rates | ExchangeRate-API | 6 hours |
| US-listed stocks | Alpha Vantage (free key, 25 calls a day) | Daily |

Nairobi Securities Exchange shares have no free feed here, so their prices are entered by hand. Stock prices are not
adjusted for splits.

## Before putting it online

`compose.yaml` is for local use. Production needs `DEBUG=0`, a `SECRET_KEY`, `ALLOWED_HOSTS`, real database
credentials, HTTPS, a web server for the built frontend that forwards `/api`, and durable private storage and
backups for the database and uploads. No AWS setup is included yet. There is also no password reset or email delivery.
