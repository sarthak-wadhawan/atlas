# Atlas architecture

A small local app with no build pipeline. The supplied v2 calculator library, source texts, SQLite data, and existing watchlist behavior remain the foundation.

- `index.html`: landing and workspace views, semantic controls and three sidebar destinations.
- `assets/app.css`: shared theme tokens, approved landing and workspace geometry, responsive rules.
- `assets/theme.js`: theme applied before first paint.
- `assets/app.js`: watchlist, stock detail, explanations and existing calculation tools.
- `assets/atlas.js`: routing, red-only canvas animation, theme toggle, momentum and News UI.
- `server.py`: local HTTP routes, request validation, Alpaca gateway, SQLite watchlist and shared market-data cache.
- `market_events.py`: independent source fetches, iCalendar parsing, Census/FOMC parsing, Finnhub dates and SEC ticker-to-CIK/filings mapping; per-source TTLs and stale fallback.
- `momentum.py`: small research universe, paginated completed-session price history, deterministic filters and ranking.
- `calculations.py`: preserved deterministic course-topic models.
- `tests/`: regression and mocked provider/HTTP tests.

## API

| Route | Result |
|---|---|
| `GET /api/status` | Credential presence and IEX feed metadata; never returns secrets |
| `GET /api/watchlist` | Persistent symbols |
| `POST /api/watchlist` | Add, remove, import Yahoo CSV |
| `GET /api/quotes?symbols=AAPL,MSFT` | IEX snapshots |
| `GET /api/sparklines` | Batched one-month watchlist history |
| `GET /api/history?symbol=AAPL&range=3M` | Individual IEX daily bars |
| `GET /api/news?symbol=AAPL` | Ticker news links |
| `GET /api/momentum` | Price screen with benchmark, exclusions, failures and earnings evidence |
| `GET /api/events?days=14` | Chronological normalized events, independent source status |
| `GET /api/filings?symbol=NVDA` | SEC EDGAR filings and source status |
| `POST /api/calculate/{tool}` | Preserved validated calculator endpoint |

Requests are server-side; provider keys stay local. The static allowlist excludes `.env` and the SQLite database. No order routing or artificial data. The application reports provider failures instead of presenting examples as real observations. Database write operations retain the original schema.
