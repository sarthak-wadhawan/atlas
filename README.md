# Atlas

**Stock market research, simplified.**

Atlas is a financial research web application that brings stock market data, quantitative screening, financial analysis, economic calendars and corporate disclosures into one platform. Built with Python, HTML, CSS, JavaScript, SQLite, Supabase, Vercel, Alpaca, Finnhub and SEC EDGAR.

## Functionality

Atlas allows a user to:

- Sign up and log in using email/password or Google authentication.
- Create and manage a personal stock watchlist, or import an existing Yahoo Finance watchlist.
- Monitor stock prices, daily returns, historical performance and company news.
- Identify high-momentum stocks using quantitative screening and benchmark-relative performance.
- Analyze options, investment cash flows and portfolio covariance using deterministic financial models.
- Track upcoming corporate earnings, Federal Reserve decisions and economic releases, including inflation, employment and GDP data.
- Search for SEC filings by stock ticker and access the original documents.
- Switch between light and dark mode.

## Demo

### 1. Homepage

### 2. Authentication

### 3. Stock Watchlist

### 4. Stock Research and Momentum Screening

### 5. Financial and Options Analysis

### 6. Upcoming Market Events and Earnings

### 7. SEC Filings

## Quantitative Research

Atlas ranks a defined research universe using **12–1 month price momentum**, calculated from completed daily trading sessions. The screen excludes stocks with nonpositive momentum, prices below their 200-day moving average, a last close below $5 or average 20-session IEX dollar volume below $1 million. It also reports six-month returns relative to SPY, when comparable data is available, and upcoming earnings risk.

The screening thresholds are implementation choices, not a validated trading strategy. The rankings are intended to identify candidates for further research, not to generate buy or sell signals.

The financial analysis module includes:

| Model | Purpose |
| --- | --- |
| Black–Scholes call and put | Estimate theoretical European option prices |
| Option payoff and profit | Evaluate outcomes across underlying prices |
| Model vs. market price | Compare theoretical and observed option prices |
| Implied volatility | Infer volatility from a given option price |
| Net present value (NPV) | Discount future cash flows |
| Internal rate of return (IRR) | Estimate the discount rate at which NPV is zero |
| Covariance | Measure historical co-movement between return series |

## System Design

```mermaid
flowchart TD
    U[User] --> F[Atlas Frontend - HTML, CSS, JavaScript]
    F --> R{Runtime Environment}
    R -->|Production| V[Vercel Python Gateway]
    R -->|Local| L[Local Python HTTP Server]
    V --> B[Atlas Backend]
    L --> B
    B --> A[Authentication and Authorization]
    A --> SA[Supabase Auth]
    SA --> G[Google OAuth]
    A -->|Production| DB[(Supabase PostgreSQL)]
    A -->|Local| SM[In-memory Sessions]
    B --> W[User Watchlists]
    W -->|Production| DB
    W -->|Local| SQ[(SQLite)]
    B --> Q[Momentum Screening and Financial Calculators]
    B --> C[Market Data and Calendar Adapters]
    Q --> C
    C --> P[Alpaca IEX and News]
    C --> E[Finnhub Earnings Calendar]
    C --> M[Federal Reserve, BLS, BEA, Census]
    C --> S[SEC EDGAR]
```

The Python backend retrieves and caches external data, executes financial calculations, and authorizes research requests against authenticated sessions. Provider secrets remain on the server. Supabase Auth handles identity verification, including Google OAuth.

Atlas supports two runtime configurations:

| Component | Local development | Vercel deployment |
| --- | --- | --- |
| Backend | Python HTTP server | Python serverless gateway |
| Sessions and OAuth flows | In-memory storage | Supabase PostgreSQL |
| User watchlists | SQLite, isolated by user | Supabase PostgreSQL, isolated by user |
| Connection | Localhost HTTP | HTTPS on the configured public origin |

The production gateway uses restricted server-side storage for sessions, OAuth flows and watchlists. Row-level security is enabled on these tables, with direct access denied to anonymous and authenticated browser clients. The backend authorizes user-specific operations. Local watchlists are not automatically transferred to production.

## Technologies Used

- HTML, CSS and vanilla JavaScript — frontend
- Python — HTTP server, data integration and quantitative analysis
- SQLite — local watchlist storage
- Supabase PostgreSQL — persistent production sessions, OAuth flows and per-user watchlists
- Vercel — frontend hosting, HTTPS and Python serverless functions
- Supabase Auth — account management and authentication
- Google OAuth — third-party sign-in
- Alpaca Market Data API — IEX stock prices and historical bars; company news
- Finnhub API — earnings calendar
- SEC EDGAR API — corporate filings
- Federal Reserve, BLS, BEA and Census Bureau — official economic release schedules

## How to Run Locally

**Step 1 — Clone the repository:**

```bash
git clone https://github.com/sarthak-wadhawan/atlas.git
cd atlas
```

**Step 2 — Create a `.env` file in the project root:**

```bash
cp .env.example .env
```

Add your own credentials to `.env`:

```dotenv
APCA_API_KEY_ID=
APCA_API_SECRET_KEY=
ALPACA_FEED=iex
FINNHUB_API_KEY=
SEC_USER_AGENT="Your Name your@email.com"
SUPABASE_URL=
SUPABASE_PUBLISHABLE_KEY=
```

Alpaca's IEX feed is used for stock data. Finnhub earnings-calendar access depends on your account's entitlement. SEC EDGAR requires an identifying user agent with a real contact email, not an API key. Government calendars require no API key.

**Step 3 — Configure Supabase Authentication:**

1. Create a Supabase project and enable email authentication.
2. For local-only development, set the Site URL to `http://127.0.0.1:8765`. If deploying to Vercel, use the production origin as the Site URL and retain the local callback in the redirect allowlist.
3. Add `http://127.0.0.1:8765/auth/callback` as an allowed redirect URL.
4. To enable Google sign-in, create a Google OAuth web client, register `https://<your-project-ref>.supabase.co/auth/v1/callback` as its authorized redirect URI, and enter its client ID and secret in Supabase's Google provider settings.

Keep the Google client secret in Supabase. Do not commit `.env`, private keys or local databases. Configure custom SMTP if general public email signup and password recovery are required.

**Step 4 — Run the application:**

```bash
python3 server.py
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765).

Python 3.9+ is required. No npm installation or frontend build step is needed. On Windows, install `tzdata` if the system lacks IANA timezone data.

## Deploying to Vercel

**Step 1 — Prepare Supabase storage:**

Run the contents of `supabase.sql` in the Supabase SQL Editor. The migration creates `atlas_sessions`, `atlas_oauth_flows` and `atlas_watchlists`, with restricted server-side access and a watchlist RPC. Obtain a server-only Supabase secret key from Settings → API Keys.

**Step 2 — Configure authentication URLs:**

Set the Supabase Site URL to your production Vercel origin and allow both the production `/auth/callback` URL and `http://127.0.0.1:8765/auth/callback`. Keep the Google OAuth redirect URI pointing to Supabase's `/auth/v1/callback` endpoint.

**Step 3 — Configure Vercel:**

Import the GitHub repository, select the Other framework preset, and set the root directory to the folder containing `server.py` and `vercel.json`. Leave build and output directory overrides disabled. Keep Vercel system environment variables enabled; `VERCEL=1` activates cloud mode.

Add the seven environment variables listed in the local `.env` example above, plus the following production-only variables, under Settings → Environment Variables:

```dotenv
ATLAS_PUBLIC_ORIGIN=https://your-deployment.vercel.app
SUPABASE_SECRET_KEY=
```

Set the actual production origin without a trailing slash. Mark all private API credentials and the Supabase secret key as sensitive. Never expose the Supabase secret key in frontend code or commit it to GitHub. Google OAuth credentials remain in Supabase. The configured public origin must match the hostname used to access Atlas.

**Step 4 — Deploy and verify:**

Deploy the repository. `vercel.json` routes authentication and research API requests to `api/gateway.py`, while serving the frontend as static assets. Vercel does not start the local Python socket server.

In a signed-out browser, verify that `/api/auth/session` returns HTTP 200 with `{"user":null,"recovery":false}`. Then test `/login`, Google sign-in, browser Back navigation, watchlist persistence after refresh and sign-out, and isolation between separate accounts.

See [DEPLOYMENT.md](DEPLOYMENT.md) for the detailed patch setup and troubleshooting instructions (if copied from the deployment patch).

## Project Structure

| File / Directory | Purpose |
| --- | --- |
| `index.html` | Homepage and research workspace |
| `login.html` | Authentication interface |
| `assets/` | Stylesheets, frontend scripts and favicon |
| `server.py` | HTTP server, market data gateway and API routes |
| `atlas_auth.py` | Supabase integration and session handling |
| `cloud_store.py` | Server-side Supabase storage for production sessions, OAuth flows and watchlists |
| `api/gateway.py` | Vercel Python serverless entry point |
| `vercel.json` | Production routing and deployment configuration |
| `supabase.sql` | PostgreSQL schema, restricted access policies and watchlist RPC |
| `momentum.py` | Quantitative stock screening |
| `calculations.py` | Financial and options models |
| `market_events.py` | Economic calendars, earnings and SEC integrations |
| `migrate_watchlist.py` | Copy a legacy watchlist to an authenticated user |
| `data/` | Local SQLite data created at runtime |
| `sources/` | Research and course reference material |
| `tests/` | Regression and integration tests |

## Testing

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

The deployment patch adds mocked gateway tests for persistent OAuth flows, session refresh, logout, account isolation and host/origin validation, together with a simulated browser Back-navigation test. If the optional JavaScript test from the patch is installed, run:

```bash
node tests/test_back_navigation.js
```

See [TEST_REPORT.md](TEST_REPORT.md) and [ARCHITECTURE.md](ARCHITECTURE.md) for additional technical details. The deployment patch passed local and mocked gateway tests; live Vercel execution, Supabase migration, Google OAuth and external provider access must still be verified with your own accounts.

## Data Sources

- [Alpaca Market Data](https://docs.alpaca.markets/us/docs/market-data-faq)
- [Finnhub Earnings Calendar](https://finnhub.io/docs/api/earnings-calendar)
- [SEC EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
- [Federal Reserve FOMC Calendar](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm)
- [Bureau of Labor Statistics Calendar](https://www.bls.gov/help/hlpiCAL.htm)
- [Bureau of Economic Analysis Release Schedule](https://www.bea.gov/news/schedule/icalendar)
- [US Census Bureau Economic Indicators](https://www.census.gov/economic-indicators/calendar-listview.html)
- [Supabase Authentication](https://supabase.com/docs/guides/auth)
- [Vercel Python Runtime](https://vercel.com/docs/functions/runtimes/python)

## Notes

Atlas is a research tool, not a financial adviser. 
The deployment patch adds a Vercel-compatible gateway and persistent Supabase storage while retaining the original local development workflow. Live production verification remains necessary. Before wider public use, evaluate rate limiting, session cleanup, security, email delivery, provider quotas and appropriate data-provider licensing.
