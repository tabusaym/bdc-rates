# Decisions log

Open questions from the handoff doc, with the default chosen and why. Change
any of these by editing config/settings.yaml and adding a dated line here.

| Date | Question | Decision | Why |
| --- | --- | --- | --- |
| 2026-12-09 | Sample start | 2012-01-01 | More listed BDCs, covers the 2015-18 hikes, 2020, 2022-23 hikes and the cuts. Agreed with Taha. |
| 2026-12-09 | Rate measure | 2Y Treasury (FRED DGS2) first; fed funds / SOFR futures measures in M4 | Free, long history; swap after pipeline works. Agreed with Taha. No paid CME DataMine without asking. |
| 2026-12-09 | Strategy form | Long-only, hedged with BIZD (primary); long/short as a secondary check | No borrow data needed; simpler to defend. Agreed with Taha. |
| 2026-12-09 | Purpose / rigor bar | Recruiting portfolio piece first; possible personal trading or pitch to RiverNorth only if alpha survives costs out of sample | Sets the bar: honest null results are a valid outcome. |
| 2026-12-09 | Frequency | Weekly (Friday) for regressions; daily for FOMC and dividend event studies | Weekly cuts noise; events need daily timing. |
| 2026-12-09 | Holdout | 2025-01-01 onward is untouched until the final evaluation | Overfitting rule in the doc; covers the most recent cut cycle. |
| 2026-12-09 | Backtest liquidity filter | 60-day median dollar volume >= $1M; no filter for the explanatory regressions | Matches the doc; threshold to be checked against the count of eligible names per year. |
| 2026-12-09 | Dividend definition | Regular dividend only for coverage; supplemental/special stored separately and tested as a robustness check | Base dividends are what managers defend and what retail anchors on. |
| 2026-12-09 | NAV nowcast | v1.5 (after M3) | Keep v1 simple; the raw discount comes first. |
| 2026-12-09 | Software-loan exposure tagging | Deferred to v2 | Hand-tagging is expensive; separate from the rate question. |
| 2026-12-09 | Universe scope | Credit BDCs for the main analysis; venture-equity BDCs (GSVC/SSSS/NSLR, TINY, XRDC, RVII, Firsthand, Rand, Equus) kept in the universe but flagged and excluded from the main regressions | Their NAVs are equity marks; the rate-earnings channel does not apply. |
| 2026-12-09 | BDC window | A company is in the universe only while it is both exchange-listed and a BDC (Medallion until 2018-04, Newtek 2014-11 to 2023-01, Harris & Harris until 2017-03, AFC from 2025-12-31) | Avoids mixing in non-BDC periods. |
| 2026-12-09 | Prices for dead BDCs | Tiingo API (Taha chose it; his key, kept outside the repo) | Covers 17 of 20 dead names with full history. |
| 2026-12-09 | Futures history source | Databento free signup credit for every ZQ/SR3 contract; Yahoo front-month + bill-curve proxy until then | Yahoo drops expired contracts; Nasdaq Data Link is blocked and CME DataMine is paid. Chosen by Taha. |
| 2026-12-09 | Near-meeting odds vs 12M implied rate | Build and compare both | Taha noted long-horizon odds forecast poorly; the model measures reactions to changes in expectations, not their accuracy. |
| 2026-12-09 | Credit control for 2012+ | HYG/JNK returns and Baa-10Y spread; ICE HY OAS only from 2023-12 | FRED truncated ICE history to ~3 years. |
| 2026-12-09 | Rate sensitivity measure (M6) | Read each filing's full Item 7A table at the implied shock (interpolated, flat beyond the disclosed range) rather than a single S per 100 bp | The tables already reflect floors and fixed/floating debt; one S misses the asymmetry when floors bind. Single-S formula kept for filings with one shock. |
| 2026-12-09 | Known date for 10-Q/10-K data (M6) | Usable from the day after the EDGAR filing date | Filing dates have no time of day; many are filed after the close. |
| 2026-12-09 | M7 dependent variable | Weekly discount change with that week's dividends added back, winsorized 1/99%; price-only and unwinsorized as checks | The ex-dividend drop is not a valuation change; a handful of extreme weeks otherwise dominate. |
| 2026-12-09 | M7 sample | 2012-01 to 2024-12 (holdout 2025+ untouched); credit BDCs only | Holdout rule. |
| 2026-12-09 | H2 sensitivity measure | % of run-rate NII lost per 100 bp of cuts (Item 7A S(-100) / trailing-4Q NII x 4), as of filing date + 1 day; S(+100) and liability offset as alternatives | Matches the handoff's NII rate beta. |
| 2026-12-09 | Dividend cut definition (M8) | Annualized split-adjusted regular dividend down >= 5% vs the median of the prior 3 payments, persisting 2 payments; announcement = earliest EDGAR filing declaring the new amount; hand review in config/dividend_cut_review.yaml | Payment data mixes base, supplemental and special amounts; the declaration text is the only reliable check. |
| 2026-12-09 | Predicted vs surprise cut | Median forward coverage over the 13 weeks before the announcement < 1.0 = predicted | Handoff definition ("below 1.0 for at least one quarter"). |
| 2026-12-09 | Event-study return model | Daily total return vs leave-one-out credit-BDC average, SPY, HYG, est. days -250..-30; FOMC uses SPY + HYG only | Returns avoid the mechanical NAV jump on earnings days; FOMC keeps the sector-wide effect. |
| 2026-12-10 | Fresh data after the spent holdout (M12) | BDC 2007-11 price backcast and a credit-CEF universe with daily NAV (dev 2006-15, OOS 2016-26); six hypotheses pre-registered with a Holm correction | The 2025-26 holdout was used in M10; new ideas need data nobody has looked at. |
| 2026-12-10 | CEF NAV split handling | Divide served price/NAV by the nearest whole split factor of that fund | Yahoo NAV tickers are split-adjusted inconsistently (ACP 1:4, DHY 1:10). |
