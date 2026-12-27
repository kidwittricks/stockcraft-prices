# stockcraft-prices

End-of-day stock prices for [StockCraft](https://stockcraft.app), refreshed every weekday by a GitHub Actions job.

- **Source:** IEX historical data (HIST, TOPS feed). IEX posts each trading day's file the next morning and keeps about five trading days online.
- **Price:** the last regular-hours round-lot trade on IEX for each ticker (IEX's official close where IEX publishes one). This is not the consolidated closing price.
- **Files:** `prices.json` (what StockCraft reads) and `history.json` (daily closes used for changes and charts).

Data provided for free by IEX. By accessing or using IEX Historical Data, you agree to the [IEX Historical Data Terms of Use](https://www.iex.io/legal/hist-data-terms).
Prices reflect trading on IEX only and do not reflect trading on other markets. They are a reference point, not a basis for trading decisions.
