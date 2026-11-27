# Atlas 3 verification report

## Automated results

- Python unittest discovery: **34 tests passed, 0 failures**. Includes the original nine calculator tests, watchlist persistence/import validation, IEX request enforcement, quote parsing, batched sparklines, calendar timezones and DST, FOMC and Census parsing, Finnhub timing, SEC filing links, stale/unavailable responses, deterministic momentum and local HTTP endpoint checks.
- JavaScript syntax checks: `app.js`, `atlas.js`, `theme.js` passed.
- Offline Chromium DOM/interaction test: passed. The actual HTML, CSS and JavaScript were loaded into a browser with explicit fixture responses. Checked landing, theme storage read/write, navigation, calendar filters and range, SEC tab, add/remove ticker, chart range, momentum screen, NPV calculation using actual Python calculator, explanation panel, and mobile overflow at 390px. No JS runtime errors. This test is not a live integration test or a full accessibility audit.
- Visual inspection: 1280 × 800 and 390 × 844 rendered screenshots reviewed for landing, News and mobile watchlist. Additional browser screenshots captured for stock, calculator, SEC and momentum views. Fixtures are test data, not current market information.
- Preservation: original SQLite database, watchlist CSV, `calculations.py`, `sources/course.txt` and `sources/perplexity.txt` match the uploaded archive byte-for-byte; SQLite integrity check returned `ok`; original watchlist contains 32 tickers.
- No actual `.env`, macOS archive metadata, `__pycache__` or fixture screenshots included in release.

## Run tests again

```sh
python3 -m unittest discover -s tests -v
node --check assets/app.js
node --check assets/atlas.js
node --check assets/theme.js
```

Optional offline browser test (development only): install Playwright and its Chromium browser, then run `python3 tests/browser_smoke.py`. To use an existing Chromium executable, set `ATLAS_TEST_CHROMIUM` to its absolute path. Screenshots are written to `artifacts/browser-smoke/`.

## Live acceptance checklist — on your machine

Outbound network requests were blocked in the build environment, and Chromium localhost navigation was blocked by environment policy. The local HTTP tests ran through an actual loopback Python server, while the UI smoke test used offline fixtures. No claim is made that live provider access or entitlements have been verified.

1. Copy your existing `.env` into the extracted Atlas folder. Start `python3 server.py` and open `http://127.0.0.1:8765`.
2. Open Stocks. Confirm real quotes and charts appear, and the latest trade timestamps are reasonable. Outside trading hours, stale prices are expected. Confirm `/api/status` returns `feed: iex` and no SIP permission error. Refresh and open one ticker's chart/news.
3. Open News. Verify BLS, BEA, Census and Federal Reserve source statuses and compare the next release dates with official source links. Check dates around weekends, holidays and DST changes. Confirm failures are labeled unavailable or cached.
4. Set `FINNHUB_API_KEY` with earnings-calendar access. Restart server and check a known upcoming earnings date against company investor relations. Verify a provider failure does not produce fake earnings.
5. Set a real `SEC_USER_AGENT`. Open SEC filings, search NVDA or AAPL, and open an EDGAR document. Verify provider status and that timestamps/filing links match SEC.
6. Open Stock picks. Inspect the as-of date, exclusions, SPY availability, earnings risk and SEC research action. This is a research screen, not an audited trading strategy.
7. Toggle both themes, reload, test browser back/forward and use your normal Safari/Chrome window size. Test import and calculators using a backup of your database if you want to avoid modifying your existing watchlist.

Live market-data verification, full provider payload coverage, Safari-specific browser tests, and deployment security remain outside this build's verified scope.
