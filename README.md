# Atlas

A local research desk: **Stocks · Analyze · News**. Built from the supplied Market Atlas v2 project, with the approved neutral light/dark visual direction. No trading endpoints or synthetic market data in the application.

## Run (macOS / Linux)

1. Extract the ZIP. Open the `Atlas` folder in VS Code or Terminal.
2. Copy the `.env` from your previous Market Atlas folder into this folder. Its Alpaca credentials are unchanged. This release deliberately does **not** contain the original secret file. Your original SQLite database and watchlist CSV are included.
3. Run:

   ```sh
   python3 server.py
   ```

4. Open http://127.0.0.1:8765. Keep the terminal open; Ctrl+C stops the server.

Alternatively run `bash start.sh`. On Windows run `start.bat`. Python 3.9+ is required (Python 3.11+ recommended). No npm, build step, database server or third-party Python libraries are needed on a standard macOS/Linux system. If Python cannot locate IANA timezone data on Windows, run `py -3 -m pip install tzdata` once.

## Connect providers

Copy `.env.example` to `.env` **only if you do not already have an `.env`**. Use the exact variable names below, entering your own values locally. Never commit the file or enter API keys in browser code.

```dotenv
APCA_API_KEY_ID=your_existing_key
APCA_API_SECRET_KEY=your_existing_secret
FINNHUB_API_KEY=your_earnings_calendar_key
SEC_USER_AGENT="Atlas Research Your Name your@email.com"
```

- **Alpaca**: your Basic plan is sufficient for IEX stock data. All stock calls explicitly use `feed=iex`; no SIP entitlement, silent fallback, or fake quotes. The existing credential search order (shell, `.env`, `ALPACA_ENV_FILE` and prior user paths) is retained. IEX does not represent all US exchange trades/volume.
- **Earnings**: obtain a key at https://finnhub.io/ and ensure your account has access to `/calendar/earnings`. The key is separate from Alpaca. Access/entitlements may change. Dates can be estimates; Atlas shows before open, after close, during hours or time unannounced rather than inventing an exact time. No earnings are fabricated if the service is unavailable. Company investor relations remains the final authority.
- **SEC EDGAR**: no API key. Set `SEC_USER_AGENT` to identify yourself and provide a real contact email, per SEC fair-access guidance. It is sent only to SEC requests, never exposed in browser data. The browser can search any mapped ticker.
- **Official calendars**: BLS, BEA, Census and the Federal Reserve require no credentials. Each source reports its own status; one source failing does not discard the other sources' results.

## What is included

### Landing

The approved letter-grid hero, fixed **Keep it simple** headline, red confined to the animation, neutral theme toggle saved locally, monochrome Atlas placeholder mark and favicon. The hero respects reduced-motion preferences. Click Stocks, Analyze or News to enter the workspace; click Atlas to return. Hash routes support browser back/forward and deep links.

### Stocks

- Original persistent watchlist (including the 32 tickers from the uploaded database), ticker add/remove, Yahoo export import, latest trade, day change, price sparklines, individual ticker charts and publisher-linked news.
- Stock picks: transparent 12–1 momentum ranking for an editable list of large-cap candidates plus your watchlist. Screen uses completed daily prices, positive 12–1 return, a 200-day trend filter, $5 minimum price, and $1m minimum 20-session average IEX dollar volume. These are **Atlas implementation choices**, not course formulas or validated strategy parameters. SPY provides a six-month relative-return benchmark. Research rows show upcoming earnings risk if available, SEC filing shortcuts, and watchlist addition. No buy or sell instructions.
- The supplied Perplexity research recommends price momentum, earnings confirmation and benchmark comparison. Atlas implements the price screen and evidence links. Automated earnings surprises, guidance revisions, verified liquidity across exchanges, PEAD signals, strategy backtests and risk-sizing are **not** claimed as implemented. The earlier v1 source code was not provided in this archive, so the stock-picks functionality is a new transparent implementation rather than a byte-identical restoration.

### Analyze

Original eight deterministic calculators and explanation panels retained: call, put, payoff/profit, model-vs-market, implied volatility, NPV, IRR and covariance. Their formula code is unchanged. The course syllabus names topics but does not fully specify equations; textbook methods remain labeled “Standard definition — not from course material.” No missing strategy parameters are invented. Source texts are retained under `sources/` and available at `/source/course` and `/source/perplexity`.

### News

Chronological schedule of market-sensitive US data and earnings. Choose next 7, 14 or 30 days, filter event types or watchlist earnings, and follow source links. All times are Eastern, including DST conversions. Known earlier releases today are omitted. FOMC decisions/press conferences use published meeting dates and regular scheduled times; meeting dates are subject to confirmation. SEC filings are a separate tab with the latest relevant documents (up to 40), direct filing links, filing and acceptance times when supplied.

## Refresh and reliability

| Feature | Source | Refresh while visible | Server cache |
|---|---|---|---|
| Prices | Alpaca IEX snapshots | 30 seconds | 12 seconds |
| Sparklines | Alpaca IEX batched daily bars | about 3 minutes | 3 minutes |
| Ticker news | Alpaca News | manual | 2 minutes |
| Momentum | Alpaca IEX completed bars | 15 minutes | 15 minutes |
| Upcoming events | BLS, BEA, Census, Fed, Finnhub | 2 minutes | 15 minutes |
| SEC filings | SEC EDGAR submissions | 2 minutes | 2 minutes; ticker map 24 hours |

The server caches repeated provider requests, and calendar data remains available with an explicit cached/stale label after transient upstream failures within the same server session. Refresh controls may reuse data still within its server cache window. The SEC adapter paces requests to no more than four starts per second. Data is near-real-time **polling**, not a streaming market-data subscription or instant push notifications; official schedules and filings only update when upstream providers publish changes. No background operation when the browser/server is closed. Coverage focuses on US national market-sensitive releases and provider-covered earnings, not every worldwide event or unscheduled market catalyst. Government/private indicators not covered by these sources (e.g. ISM/ADP and holiday-adjusted weekly claims) are not invented.

## Development and verification

```sh
python3 -m unittest discover -s tests -v
# Optional JS syntax validation (requires Node.js):
node --check assets/app.js
node --check assets/atlas.js
node --check assets/theme.js
```

See `TEST_REPORT.md` for test results and limitations. The live external services could not be exercised in the build environment; perform the live acceptance checklist there after configuring keys. The test fixtures are only in tests, never used in production routes.

The app binds only to 127.0.0.1 and is intended for personal local use. **Do not expose this server directly on the public internet**: authentication, tenant separation, provider licensing, production security and hosting require separate work.

## Data and design references

- Alpaca market data: https://docs.alpaca.markets/us/docs/market-data-faq ; https://docs.alpaca.markets/us/reference/stockbars
- BLS calendar: https://www.bls.gov/help/hlpiCAL.htm
- BEA calendar: https://www.bea.gov/news/schedule/icalendar
- Census calendar: https://www.census.gov/economic-indicators/calendar-listview.html
- FOMC calendar: https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm ; regular release times: https://www.federalreserve.gov/newsevents/pressreleases/monetary20240809a.htm
- Finnhub: https://finnhub.io/docs/api/earnings-calendar
- SEC EDGAR: https://www.sec.gov/search-filings/edgar-application-programming-interfaces ; https://www.sec.gov/about/developer-resources
- Visual design: approved Atlas mockups; https://linear.app/homepage and https://linear.app/now/behind-the-latest-design-refresh ; restraint, type hierarchy, layout, contrast and accessibility principles from https://github.com/pbakaus/impeccable. Icons are small original inline SVGs, not redistributed Iconstica assets. Atlas is an original implementation following the approved visual references, not a pixel-for-pixel copy of Linear.
