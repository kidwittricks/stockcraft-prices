#!/usr/bin/env python3
"""Merge one day's parsed IEX trades into history.json and write prices.json.

Usage: build_prices.py day.json YYYY-MM-DD

prices.json is a map the StockCraft page reads directly:
  {"AAPL": {"price": 251.3, "pct": 0.84, "series": [..last 30 closes..]}, ...,
   "_meta": {"asOf": "2026-12-15", "source": ..., "credit": ...}}
"price" is the last regular-hours round-lot trade on IEX (IEX's official close
where IEX publishes one). It is not the consolidated closing price.
"""
import json
import os
import sys

SERIES_LEN = 30
HISTORY_LEN = 400          # trading days kept, enough for a one-year lookback


def main():
    day_path, date = sys.argv[1], sys.argv[2]
    with open(day_path) as fh:
        day = json.load(fh)['symbols']
    hist = {}
    if os.path.exists('history.json'):
        with open('history.json') as fh:
            hist = json.load(fh)
    got = 0
    for sym, row in day.items():
        px = row.get('officialClose') or row.get('last')
        if px is None:
            continue            # no IEX trade today: keep the previous close
        got += 1
        rows = [r for r in hist.get(sym, []) if r[0] != date]
        rows.append([date, round(px, 4)])
        rows.sort()
        hist[sym] = rows[-HISTORY_LEN:]
    if got == 0:
        raise SystemExit('no prices found for any ticker; refusing to overwrite')
    out = {}
    for sym, rows in sorted(hist.items()):
        closes = [r[1] for r in rows]
        price = closes[-1]
        prev = closes[-2] if len(closes) > 1 else None
        out[sym] = {
            'price': price,
            'pct': round((price / prev - 1) * 100, 2) if prev else None,
            'series': closes[-SERIES_LEN:],
            'asOf': rows[-1][0],
        }
    out['_meta'] = {
        'asOf': date,
        'source': 'IEX HIST (TOPS): last regular-hours trade on IEX',
        'credit': ('Data provided for free by IEX. By accessing or using IEX Historical Data, '
                   'you agree to the IEX Historical Data Terms of Use.'),
        'creditUrl': 'https://www.iex.io/legal/hist-data-terms',
        'note': ('Prices reflect trading on IEX only, not other markets, and are '
                 'a reference point rather than a basis for trading decisions.'),
        'tickersWithPrice': got,
    }
    with open('history.json', 'w') as fh:
        json.dump(hist, fh, separators=(',', ':'))
    with open('prices.json', 'w') as fh:
        json.dump(out, fh, indent=1)
    print('wrote prices for %d tickers as of %s' % (got, date))


if __name__ == '__main__':
    main()
