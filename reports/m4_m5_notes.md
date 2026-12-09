# M4 rate expectations and M5 controls: data notes

Built 2026-12-09. Futures from Databento CME settlements (cost $1.91 for ZQ + $1.81 for SR3 statistics, 2011-2026, from Taha's free credit). Rebuild: `python -m bdc.ingest.fred`, `python -m bdc.features.controls`,
`python scripts/build_rate_expectations.py`, `python scripts/validate_fedwatch.py`.

## Outputs

| File | What | Coverage |
| --- | --- | --- |
| `config/fomc_calendar.yaml` | Every FOMC meeting 2012-2026 plus tentative 2027, with unscheduled meetings (2013-10-16, 2014-03-04, 2019-10-04, 2020-03-02/03, 2020-03-15), the cancelled 2020-03-17/18 meeting and notation votes | Checked against federalreserve.gov calendar pages |
| `data/processed/rate_expectations_daily.parquet` | 2Y/1Y/6M yields, EFFR, SOFR, target midpoint, bill-curve 12M proxy, front-month fed funds futures, next and next-but-one meeting odds, fed funds 12M implied rate, SOFR-futures 12M rate | 2012-01-03 on, every SPY trading day (SOFR futures from 2018-05) |
| `data/processed/zq_settlements.parquet`, `sr3_settlements.parquet` | Daily CME settlement for every fed funds / 3M SOFR contract, extracted from Databento (raw ~0.5 GB files are gitignored) | 2011-2026 / 2018-2026 |
| `data/processed/controls_daily.parquet`, `controls_weekly.parquet` | Total-return index and returns for SPY, IWM, KRE, BIZD, BKLN, SRLN, HYG, JNK; HY OAS, Baa-10Y spread, VIX | BIZD from 2013-02, SRLN from 2013-04, HY OAS from 2023-12 |
| `reports/m4_fedwatch_validation.csv` | Our cut/hike odds vs FedWatch values quoted in the press | 5 dates, mean gap 3.2 pts |

## Point-in-time rules

- Every FRED value carries a `known_date`. EFFR and SOFR are published the next morning, so on day t only t-1's fixing is used. HY OAS also has a 1-day lag. Treasury yields, Baa and VIX are same-day.
- FRED dates target-range changes inconsistently (2015 on the decision day, 2020+ on the effective day), so the current policy rate only looks one day ahead on FOMC decision days.
- Unscheduled meetings are invisible to the futures math before they happen; the cancelled March 2020 meeting stays in the calendar until it was cancelled.
- The day a series is pulled is dropped (Yahoo serves an intraday bar for it).

## Measures and how they compare

- **2Y yield** (DGS2): the first-pass measure. Full history.
- **Next-meeting odds** (FedWatch method): from fed funds futures, using realized EFFR for past days of the current month and the next month's contract when a meeting falls in the last week of the month.
- **12-month-ahead implied rate** (`implied_12m`): the fed funds contract for the month 12 months out. Cross-check: the 3M SOFR futures rate for the quarter starting 12 months out (`sr3_implied_12m`) differs by 2bp on average and its weekly changes correlate 0.93. `fwd_6m12m_bill` is kept as a free fallback.
- Weekly changes in `implied_12m` correlate 0.82 (2012-15), 0.93 (2016-19) and 0.94 (2020-24) with the 2Y yield. Next-meeting expected change correlates only 0.02-0.38 with it, and next-two-meetings 0.04-0.54. That is the trade-off Taha raised: near-meeting odds are clean but mostly move around meetings, while 12-month expectations move every week. Both go into the regressions.
- 2012-2015 is the zero lower bound: cut odds are near zero by construction, so the regressions should use the 2Y or 12-month measure there.

## Validation against FedWatch

FedWatch history is not free, so the reference values are figures quoted in the press (URLs in the CSV). Gaps come from the press snapshot time (intraday vs our close) and FedWatch's own rate assumptions.

| Close | Meeting | Outcome | FedWatch (press) | Ours |
| --- | --- | --- | --- | --- |
| 2015-12-04 | 2015-12-16 | hike 25 | 79% | 74% |
| 2018-12-18 | 2018-12-19 | hike 25 | 71% | 71% |
| 2022-06-14 | 2022-06-15 | hike 75 | 89% | 88% |
| 2024-09-17 | 2024-09-18 | cut 50 | 63% | 58% |
| 2025-12-09 | 2025-12-10 | cut 25 | 90% | 95% |

## Known gaps

- **Futures data**: Yahoo only keeps live contracts, so the full history comes from Databento (CME settlements, final flag preferred; preliminary settlements arrive ~2pm CT, before the equity close). Settlement and Yahoo last-trade odds were identical on all 5 validation dates.
- **HY OAS**: FRED now serves only ~3 years of ICE BofA data (licensing). For 2012 onward use HYG/JNK returns and the Baa-10Y spread; HY OAS is a robustness check for 2024+.
- **ETF flows**: BKLN/SRLN carry flow noise, as the handoff doc warns.
