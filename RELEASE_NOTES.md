# Atlas 3 — approved design and research upgrade

- Public name Atlas, monochrome placeholder mark, favicon, saved light/dark theme and responsive letter-grid landing.
- Neutral app chrome, no eyebrow headings or pills, no market-data label at sidebar bottom. Red is reserved for the hero canvas.
- Three navigation destinations: Stocks, Analyze, News. Existing v2 watchlist, Yahoo import, ticker detail and eight calculation workflows preserved.
- Explicit IEX feed in both backend and frontend. Added batched sparkline fetches and quote refresh guards.
- Stock picks using completed-session momentum, trend/liquidity filters, benchmark comparison, earnings risk and SEC research links.
- Date-grouped US event calendar with official releases and configurable earnings source; direct SEC EDGAR filings tab.
- Original database and CSV included; `.env` excluded to avoid redistributing credentials.
- Live provider requests not verified in the build sandbox. Review setup and test report before relying on market data.
