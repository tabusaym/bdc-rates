# M1: universe and prices (2026-12-09)

## Result

- **74 exchange-listed BDCs** over 2012-01 to 2026-12, including **20 that died**
  (merged, acquired, liquidated or converted out of BDC status), 94 ticker spells.
  Hand-curated in `config/universe.yaml`; `scripts/build_universe.py` fails if any
  EDGAR-derived candidate is missing from it or from its `excluded` list (14 excluded,
  each with a reason).
- **Daily prices, dividends, splits and an own-built total-return index** for
  **54 of 74 companies** (`data/processed/prices_daily.parquet`), with full coverage of
  each company's listed-and-BDC window (first trading day matches the listing date in
  every case checked).
- **Coverage report:** `reports/m1_price_coverage.csv`.

## How the universe was built

1. EDGAR quarterly form indexes 1996-2026: every filer of N-54A / N-54C / N-6F
   (BDC election, withdrawal, intent), plus N-2 filers that also filed an
   8-A12B (exchange registration). Five pre-1996 names (ACAS, MCGC, NGPC/OHAI,
   KED, Harris & Harris) added in `config/universe_supplement.yaml`.
2. Confirmed BDC status via an `814-` Investment Company Act file number.
3. Kept those with exchange-listing evidence and a BDC window overlapping 2012+.
4. Ticker histories and fates hand-curated from EDGAR former-name dates,
   N-54A/N-54C dates and Form 25 delisting notices. Items not yet confirmed
   against a primary source carry a `verify:` field.

## The survivorship gap (needs a decision)

Yahoo Finance drops delisted tickers, and a dead ticker that still "resolves"
is usually an unrelated security that reused it (SUNS is now a REIT, TINY an
ETF, TAXI something else). So the 20 dead names have **no free daily prices**.
They are ~137 of ~728 company-years (19%), concentrated before 2020:

| Year | BDCs needed | With prices |
| --- | --- | --- |
| 2012 | 37 | 27 |
| 2014 | 51 | 34 |
| 2016 | 52 | 36 |
| 2018 | 50 | 37 |
| 2020 | 50 | 40 |
| 2022 | 49 | 45 |
| 2024 | 51 | 48 |
| 2026 | 51 | 51 |

Dead names are exactly the ones that matter here (several were absorbed at
wide discounts: ACAS, MCGC, FULL, GARS, HCAP, ABDC, OHAI, FCRD), so running the
regressions on survivors only would bias toward discounts that "recovered".

Options, in order of preference:

1. **CRSP via WRDS**, if the university subscribes: gold standard, includes
   delisting returns, free to students.
2. **Tiingo** free API key: worth testing for delisted coverage before paying anything.
3. **EODHD** paid plan with delisted tickers (roughly $20-30/month; verify current price).
4. Proceed survivors-only for M2-M3 and treat the dead-name gap as a stated limitation
   (acceptable for pipeline building; not for final results).

## Price data conventions

- `close` = split-adjusted close (Yahoo); `close_raw` undoes splits so it can be
  compared with NAV per share as originally reported (matters for PTMN 1:10,
  MCC 1:20, OCSL 1:3, AINV 1:3, FSK 1:4, CPTA 1:6, etc.).
- `tr_index` = own total-return index, dividends reinvested at the ex-date close.
  Differs from Yahoo's adjclose by more than 0.2% on a handful of days, all
  large dividends at low prices (e.g. RAND 2020 special, March 2020), where Yahoo
  uses a multiplicative adjustment. Our version is the standard definition.
- Equus, Rand, Firsthand, PhenixFIN and Saratoga have many zero-volume days:
  liquidity filters will matter for the backtest.

## Data sources and limits

- SEC EDGAR (form indexes, submissions JSON): free; requests stay under SEC's 10/s
  fair-access limit. Set `SEC_USER_AGENT="<name> <email>"` locally.
- Yahoo Finance chart endpoint: free, unofficial, history can be revised; raw pulls
  are kept by pull date under `data/raw/prices/yahoo/`.
- Control series pulled already: BIZD, SPY, IWM, HYG, JNK, BKLN, SRLN, KRE, VIX.

## Open verification items (from `verify:` fields)

Monroe Capital acquirer (2026), ACSF 2018 sale terms, SSIC to LIEN date,
NSLR rename date, Crossroads ticker change dates, Firsthand Nasdaq delisting
date, Silver Point Specialty Lending listing status.

## Reproduce

```
pip install -e .[dev]
python -m bdc.ingest.edgar_index        # ~4 GB of form indexes, ~10 min
python scripts/fetch_submissions.py
python scripts/build_universe.py
python scripts/fetch_prices.py
python scripts/build_prices.py
pytest
```
