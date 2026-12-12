# bdc-rates

Do listed BDC discounts to NAV respond to changes in market-implied interest
rate expectations, after controlling for credit risk and market sentiment, and
does any of that response lag the point when the information was public? If
so, can the lag be traded after costs?

## Project brief
**Goal:** build and backtest a model that explains, and ideally predicts, changes in listed BDC discounts to NAV using changes in market-implied interest rate expectations, after controlling for credit risk and market sentiment. If a predictable lag exists, test whether it can be traded for alpha after costs.

**Core question:** when the market's implied probability of Fed rate cuts changes, how much, how fast and through which channel do BDC discounts respond? Does the response lag the point at which the information was public?

**Working hypothesis in one sentence:** rate cuts mechanically lower BDC earnings (floating-rate assets, partly fixed-rate liabilities), but a retail-dominated holder base reprices only when a dividend cut is actually announced, so discounts lag the math by weeks to months.

**Scope (v1):**

- Universe: exchange-listed U.S. BDCs only (no non-traded or private BDCs, no interval funds).
- Frequency: daily prices, quarterly fundamentals.
- Period: as far back as clean data allows, ideally 2012 onward to include the 2015 to 2018 hike cycle, the 2020 shock, the 2022 to 2023 hikes and the subsequent cuts.
- Output: (1) a research notebook with regressions and event studies, (2) a backtested long/short or long/hedged strategy, (3) a short write-up of findings.

**Out of scope for v1:** loan-level NAV re-marking from 10-Q schedules of investments (planned for v2), options, intraday data.

**What success looks like:**

1. A clear, statistically defensible answer on whether rate expectations explain BDC discount changes beyond credit spreads and equity beta.
2. A measured lag (or proof there is none) between changes in implied rates and discount moves.
3. An out-of-sample backtest with realistic costs, reported honestly even if the answer is "no alpha."

**Origin:** this project grew out of RiverNorth's November 2026 Market Perspectives episode on CEFs and BDCs (summary doc in the earlier chat), which argued that discount volatility creates opportunity.

## Status

| Milestone | Status |
| --- | --- |
| M1 Universe and prices | Done: 71 of 74 priced (Yahoo + Tiingo for dead names). See [reports/m1_data_notes.md](reports/m1_data_notes.md) |
| M2 Fundamentals point-in-time (with as-of join test) | Done; NII partial. See [reports/m2_data_notes.md](reports/m2_data_notes.md) |
| M3 Discount panel + Stage 0 | Done. See [reports/m3_notes.md](reports/m3_notes.md) |
| M4-M6 | Done (rates, controls, rate sensitivity). See reports/m4_m5_notes.md, reports/m6_rate_sensitivity.md |
| M7 Stages 1-2 (H1-H3) | Done: small same-week rate effect, no sensitivity interaction, no lag. See [reports/m7_gate.md](reports/m7_gate.md) |
| M8-M9 Event studies, predictive tests (H4, H5) | Done: cut reactions consistent with efficient pricing; coverage does not predict hedged returns. See [reports/m8_m9_gate.md](reports/m8_m9_gate.md) |
| M10 Backtest + holdout | Done: no signal earns alpha after costs; all negative in the 2025-26 holdout. See [reports/m10_backtest.md](reports/m10_backtest.md) |
| M11 Write-up | Done: [reports/writeup.md](reports/writeup.md) |
| M12 Second search (pre-registered, fresh data) | Done: no edge after costs; CEF discount mean reversion is real out of sample but breaks even at ~20 bp a trade. See [reports/m12_results.md](reports/m12_results.md) |
| M17 Token unlocks (pre-registered event study) | Done: no rule-based pass; tokens with vesting bleed vs BTC/ETH regardless of unlock timing. See [reports/m17_token_unlocks_results.md](reports/m17_token_unlocks_results.md) |

## Rules for this codebase

- Raw data in `data/raw/` is never edited; every transform is a script.
- Every fundamental row carries a `known_date`; all joins are as-of joins on `known_date <= t`.
- Dead and merged BDCs stay in the universe.
- Every regression specification tried is logged to `reports/spec_log.csv`, including failures.
- 2025-01-01 onward is a holdout, untouched until the final evaluation.
- Decisions on open questions: [reports/decisions_log.md](reports/decisions_log.md).

## Layout

```
config/      universe.yaml (hand-curated, checked against EDGAR), settings.yaml
data/raw/    untouched downloads   data/interim/  parsed   data/processed/  point-in-time panels
src/bdc/     ingest/ clean/ features/ models/ backtest/ utils/
scripts/     runnable pipeline steps
tests/       pytest
reports/     notes, coverage, decisions and spec logs, figures
```

See [reports/m1_data_notes.md](reports/m1_data_notes.md) for how to reproduce.
