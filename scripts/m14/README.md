# M13 pipeline (CEF events)

Scratch-style scripts, run from a work directory (`/home/user` in the original run; paths are
hard-coded there). Order:

1. `get_idx.py`, `parse_idx.py`: EDGAR quarterly form indexes 1996-2026 (2012 Q2-Q4 form.idx is
   empty on EDGAR, so daily indexes are used for those quarters).
2. `subs.py`, `tick.py`: CEF universe (N-2/N-CSR filers minus open-end, BDC, interval funds;
   listed) and one filing per fund for ticker extraction.
3. `extract_tick.py`: ticker candidates from filing text; `yahoo_live.py`: Yahoo price + NAV for
   live funds; `tg.py` + `tiingo_dead.py`: Tiingo prices for dead funds (two tokens, rotated,
   throttled to the free hourly cap), ticker accepted only if dates fit the fund's filing life.
4. `hdr2.py`: SEC headers for 13D / proxy filings (subject vs filer).
5. `fts.py`: EDGAR full-text search hits (rights offerings, liquidation, reorganization).
6. `build_events.py`: event lists -> `data/processed/m14/ev_*.csv`.

Raw downloads (EDGAR indexes, Yahoo `m13.json`, Tiingo JSON) are not committed (~4 GB).
