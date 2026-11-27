# Atlas

**Stock market research, simplified.**

Atlas is a financial research web application that brings stock market data, quantitative screening, financial analysis, economic calendars and corporate disclosures into one platform. Built with Python, HTML, CSS, JavaScript, SQLite, Supabase, Alpaca, Finnhub and SEC EDGAR.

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

The Python backend retrieves and caches external data, executes financial calculations, and authorizes research requests against authenticated sessions. Provider secrets remain on the server. Supabase handles identity verification, while watchlists are stored locally in SQLite and isolated by user.

## Technologies Used

- HTML, CSS and vanilla JavaScript — frontend
- Python — HTTP server, data integration and quantitative analysis
- SQLite — local watchlist storage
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
FINNHUB_API_KEY=
SEC_USER_AGENT="Your Name your@email.com"
SUPABASE_URL=
SUPABASE_PUBLISHABLE_KEY=
```

Alpaca's IEX feed is used for stock data. Finnhub earnings-calendar access depends on your account's entitlement. SEC EDGAR requires an identifying user agent with a real contact email, not an API key. Government calendars require no API key.

**Step 3 — Configure Supabase Authentication:**

1. Create a Supabase project and enable email authentication.
2. Set the Site URL to `http://127.0.0.1:8765`.
3. Add `http://127.0.0.1:8765/auth/callback` as an allowed redirect URL.
4. To enable Google sign-in, create a Google OAuth web client, register `https://<your-project-ref>.supabase.co/auth/v1/callback` as its authorized redirect URI, and enter its client ID and secret in Supabase's Google provider settings.

Keep the Google client secret in Supabase. Do not commit `.env`, private keys or local databases. Configure custom SMTP if general public email signup and password recovery are required.

**Step 4 — Run the application:**

```bash
python3 server.py
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765).

Python 3.9+ is required. No npm installation or frontend build step is needed. On Windows, install `tzdata` if the system lacks IANA timezone data.

## Project Structure

| File / Directory | Purpose |
| --- | --- |
| `index.html` | Homepage and research workspace |
| `login.html` | Authentication interface |
| `assets/` | Stylesheets, frontend scripts and favicon |
| `server.py` | HTTP server, market data gateway and API routes |
| `atlas_auth.py` | Supabase integration and session handling |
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

See [TEST_REPORT.md](TEST_REPORT.md) and [ARCHITECTURE.md](ARCHITECTURE.md) for additional technical details. Live provider access and OAuth settings must be verified with your own accounts.

## Data Sources

- [Alpaca Market Data](https://docs.alpaca.markets/us/docs/market-data-faq)
- [Finnhub Earnings Calendar](https://finnhub.io/docs/api/earnings-calendar)
- [SEC EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
- [Federal Reserve FOMC Calendar](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm)
- [Bureau of Labor Statistics Calendar](https://www.bls.gov/help/hlpiCAL.htm)
- [Bureau of Economic Analysis Release Schedule](https://www.bea.gov/news/schedule/icalendar)
- [US Census Bureau Economic Indicators](https://www.census.gov/economic-indicators/calendar-listview.html)
- [Supabase Authentication](https://supabase.com/docs/guides/auth)

## Notes

Atlas is a research tool, not a brokerage, trading bot or financial adviser. Market data refreshes through polling and caching, not continuous streaming. IEX data covers a single exchange rather than the entire US stock market. Earnings dates and economic schedules are subject to change.

The current server is designed for local development. Public deployment requires HTTPS, production session storage, rate limiting, a security review and appropriate data-provider licensing.
