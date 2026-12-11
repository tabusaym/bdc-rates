# M16 pipeline (odd-lot tender offers)

Scratch-style scripts run from `/home/user/m16` (paths hard-coded). Order:
1. `fts.py`: EDGAR full-text search for "odd lots" in SC TO-I / SC TO-I/A, 2001-2026.
2. `fetch.py`: offers (first SC TO-I per filer after 90 quiet days), submissions JSON, full filing text of the offer and every amendment (~1.8 GB, not committed).
3. `parse.py`: offer type, price range, scheduled expiration, ticker; results language in amendments (final price, stated expiration, termination). `expfb.py`: schedule/extension fallback for expiration. `stated.py`: the "last reported sale price" stated in the offer, used to check the price series is the right company.
4. `yx.py` (Yahoo, unadjusted with split events) then `px.py` (Tiingo raw closes, two tokens, hourly cap) for daily prices.
5. `engine.py` -> trades.csv; `stats.py dev|holdout`.
