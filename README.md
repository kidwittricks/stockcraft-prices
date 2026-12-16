# stockcraft-prices

End-of-day stock prices for [StockCraft](https://stockcraft.app), refreshed every weekday morning by a GitHub Actions job.

- **Source:** IEX historical data (HIST, TOPS feed), published the next trading day.
- **Price:** the last regular-hours round-lot trade on IEX for each ticker (IEX's official close where IEX publishes one). This is not the consolidated closing price.
- **Files:** `prices.json` (what StockCraft reads) and `history.json` (daily closes used for changes and charts).

Data provided for free by IEX. See [IEX's HIST terms](https://iextrading.com/iex-historical-data-terms/).
Prices reflect trading on IEX only and do not reflect trading on other markets. They are a reference point, not a basis for trading decisions.
