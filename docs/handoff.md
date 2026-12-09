# BDC Discounts vs. Rate Expectations: Modeling Handoff

Dec 9, 2026 · @Taha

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

## Background: how CEFs and BDCs work

The whole project rests on one fact: a listed fund's share price and the value of what it owns are set by different people at different speeds, and the gap between them (the discount) moves for reasons that can be studied.

### Closed-end funds (CEFs)

- A CEF raises capital once, invests it, then lists its shares on an exchange. Investors exit by selling shares to other investors, not by redeeming from the fund.
- **NAV** (net asset value) = (total assets minus liabilities) / shares outstanding. It is what the holdings are worth per share.
- **Discount** = price / NAV minus 1. Negative = discount, positive = premium. Example: NAV $10, price $9 = a 10% discount.
- Because the fund never has to sell assets when holders sell shares, investor panic shows up as a wider discount, not as forced selling of the portfolio. Fund-level leverage is the exception: 1940 Act asset coverage rules (roughly 300% for debt, 200% for preferred) can force deleveraging if NAV falls far enough.

### Business development companies (BDCs)

- A BDC is a closed-end investment company regulated under the 1940 Act that lends to private, middle-market U.S. companies ("private credit"). This project studies only the exchange-listed ones.
- BDCs elect RIC tax treatment and must distribute at least 90% of taxable income, so they pay large dividends. Dividend policy is therefore central to how retail holders value them.
- **Assets are mostly floating-rate loans** priced at a spread over SOFR, often with a SOFR floor. **Liabilities are a mix** of floating-rate credit facilities and fixed-rate unsecured notes.
- **Valuation is slow and model-based.** Loans are Level 3 assets (no observable market price), valued by the manager with third-party help, and NAV is reported only quarterly, weeks after quarter end. Share prices update every second. So the measured discount is always price today versus a stale NAV.
- **Key earnings measure:** NII (net investment income) = interest and fee income minus interest expense, management fees and other expenses. NII per share versus the dividend per share tells you whether the dividend is covered.
- **ROE** for a BDC is usually NII (or total return including gains and losses) divided by NAV.
- **External vs. internal management:** most BDCs pay an outside manager a base fee plus an incentive fee, which affects how earnings respond to rates. Incentive fees often have a hurdle, so they shrink when earnings fall, cushioning the hit.

### Why price and NAV disagree

A discount is either (a) genuine mispricing, where the shares are too cheap for the true asset value, or (b) the market marking ahead of the manager, pricing losses not yet in the reported NAV. In case (b), the discount closes because NAV falls to meet the price. Separating these is the central difficulty of the project.

### Context that started this

RiverNorth's November 2026 episode reported that BDCs, which historically traded at premiums, now mostly trade at discounts. Top-tier managers sit near NAV, tier-two managers at about 60 to 70 cents on the dollar, and private credit ROEs have fallen below 5% versus the 10%+ originally marketed. RiverNorth cited lower base rates, tighter spreads on new loans, rising defaults and fear about software loans ("SaaSpocalypse") as causes, and mentioned screening BDCs with an ROE versus discount scatter plot. This project asks whether the rate piece of that story can be modeled and traded.

## Economic thesis: how rates reach the discount

For BDCs, falling rates usually hurt earnings, the reverse of a bond fund, and the reason rates move matters as much as the move itself. Rates reach the discount through four channels.

&#91;embedded content: rate channels · 4 paths from expected cuts to the discount\]

Three of the four channels widen the discount when cuts are expected; only credit relief pushes the other way, and it arrives last.

1. **Earnings channel (main one).** Floating-rate loans reset with SOFR. If most liabilities are fixed-rate notes, a cut lowers income more than interest expense, so NII falls. Each BDC discloses this in its 10-K/10-Q market risk section as a table, e.g. "a 100 bp decrease in rates changes annual NII by X." SOFR floors on loans cap the downside once rates fall to the floor.
2. **Dividend channel.** Lower NII threatens dividend coverage (NII / dividend). Retail holders anchor on the dividend, so the announced cut, not the earnings math, may be what moves the price. This is where a lag could exist.
3. **Credit channel.** Higher rates squeeze borrowers' interest coverage and raise defaults and non-accruals; lower rates relieve them. This works opposite to the earnings channel and with a longer delay.
4. **Sentiment and macro channel.** Cuts often arrive because growth is weakening, so they come bundled with wider credit spreads and risk-off equity moves. This is the main confounder.

### Expected net effect by regime

| Regime | Earnings | Credit | Expected discount |
| --- | --- | --- | --- |
| Rates rising, economy healthy | Up | Stable | Narrow or premium |
| Rates high for a long time | Up | Weakening | Mixed |
| Cuts in a soft landing | Down | Improving | Wider (earnings effect dominates) |
| Cuts because of recession | Down | Deteriorating | Widest (both hit) |

The model must therefore separate the earnings effect of expected rate changes from the credit and macro effects that travel with them.

### Where an edge could come from

- **Slow, retail holder base.** CEFs are over 90% retail-owned per RiverNorth; BDC ownership skews retail too (verify per name using 13F institutional ownership).
- **Information that is public but tedious.** Rate-sensitivity tables, floors and liability mix are all disclosed, but mapping a forward curve into each BDC's forward NII takes work.
- **Event timing.** Dividends are set quarterly, so a predictable cut can sit unannounced for up to three months after the futures curve has already implied it.

### Why it might not work

Sell-side BDC analysts publish NII sensitivity every quarter, the investable universe is small and illiquid, and price may already lead NAV and dividends efficiently. The project should be designed to detect a null result cleanly.

## Hypotheses to test

Six testable claims, ordered from most basic to most tradeable. Each lists the predicted sign so results can be read as confirm or reject.

| # | Hypothesis | Predicted result | Test |
| --- | --- | --- | --- |
| H1 | Rising implied cut probability widens BDC discounts, controlling for credit spreads and equity beta | Negative coefficient on change in expected rates vs. discount change (more cuts, wider discount) | Panel regression |
| H2 | The effect is larger for BDCs with more rate sensitivity (more fixed-rate liabilities, fewer floors near current SOFR) | Interaction term significant, right sign | Panel regression with interaction |
| H3 | Discounts react with a lag: part of the response arrives weeks after the change in implied rates | Significant coefficients on lagged rate changes | Distributed-lag model, local projections |
| H4 | Dividend cut announcements move discounts even when the cut was predictable from the futures curve | Abnormal discount widening on cut dates despite low "surprise" | Event study, split by predicted vs. surprise cuts |
| H5 | A predicted-coverage signal (forward NII / current dividend) forecasts future discount changes and dividend cuts | Low predicted coverage leads to widening and cuts | Predictive regression, logit for cuts |
| H6 | A hedged long/short strategy built on H3 to H5 earns positive risk-adjusted returns out of sample after costs | Positive alpha vs. BDC index and credit factors | Backtest |

**Null results matter.** If H1 holds but H3 and H5 fail, the market prices rate risk efficiently and there is no tradeable lag. That is still a finding worth writing up.

## Data plan

Everything needed for v1 can be assembled from free or cheap sources, except clean historical Fed-funds-implied probabilities, which may require a proxy. Every series must be stored with the date it became public, not just the period it describes.

| Dataset | Use | Likely source | Frequency | Known problems |
| --- | --- | --- | --- | --- |
| BDC share prices (total return and price) | Discount numerator, returns | yfinance or Stooq to start; paid source later | Daily | Must include delisted and merged BDCs to avoid survivorship bias |
| BDC NAV per share | Discount denominator | SEC EDGAR XBRL company facts API (10-Q, 10-K), plus earnings press releases | Quarterly | Use the filing or release date as the as-of date, never the quarter-end date |
| NII per share, total investment income, interest expense | Earnings and coverage | EDGAR XBRL; tag names vary by filer | Quarterly | Inconsistent tagging; expect manual mapping per company |
| Dividends: declared amount, declaration date, ex-date, special dividends | Coverage, cut events | Company 8-Ks and press releases; ex-dates from yfinance | Quarterly or monthly | Declaration date matters for event studies; yfinance has ex-dates only |
| Rate-sensitivity tables | Per-BDC NII beta to rates | 10-K/10-Q Item 7A (quantitative disclosures on market risk) | Quarterly | Free text and tables; needs parsing, possibly by hand for v1 |
| Liability mix (fixed vs. floating), loan floors | Rate sensitivity features | 10-K/10-Q debt footnotes and schedule of investments | Quarterly | Messy; approximate for v1 |
| Implied policy-rate path / cut probability | Main explanatory variable | Fed funds futures (CME ZQ) and SOFR futures (CME SR3); CME FedWatch for current odds; CME DataMine for history (paid) | Daily | Free history is limited; see proxies below |
| Treasury yields (2Y, 10Y), SOFR, effective fed funds | Proxies and controls | FRED (DGS2, DGS10, SOFR, EFFR) | Daily | SOFR only starts 2018; use LIBOR or EFFR before |
| High-yield credit spread | Credit control | FRED ICE BofA HY OAS (BAMLH0A0HYM2); or HYG/JNK ETF returns | Daily | FRED history for ICE series may be truncated; check before relying on it |
| Leveraged loan prices | Credit control closer to BDC assets | BKLN or SRLN ETF prices; Morningstar LSTA index if available | Daily | ETF flows add noise |
| Equity market and sector | Beta controls | SPY, Russell 2000 (IWM), BDC ETF BIZD, regional banks (KRE) | Daily | BIZD starts 2013 |
| Volatility | Risk-off control | VIX (FRED VIXCLS) | Daily | None major |
| FOMC meeting and statement dates | Event study | Federal Reserve website calendar | Event | Include unscheduled meetings (e.g. March 2020) |
| Institutional ownership | Retail-share proxy | 13F filings (EDGAR) | Quarterly | 45-day reporting lag |
| Non-accruals, PIK income share | Credit quality features (v1.5) | 10-Q MD&A and schedule of investments | Quarterly | Not consistently tagged |

### Proxies for implied rate expectations

In order of preference:

1. Implied probability of a cut at the next one or two FOMC meetings, computed from fed funds futures prices (the FedWatch method).
2. Market-implied policy rate 6 or 12 months ahead from SOFR futures or OIS.
3. The 2-year Treasury yield, which closely tracks expected policy over the next two years. Free, long history, good first pass.

Start with the 2Y yield to get the pipeline working, then swap in a futures-based measure.

### Universe

All U.S. exchange-listed BDCs over the sample, including ones that were acquired, merged or delisted. Examples of current large names to sanity-check the pipeline: ARCC, OBDC, BXSL, FSK, MAIN, GBDC, HTGC, TSLX, PSEC, OCSL. Apply a liquidity filter (e.g. minimum average daily dollar volume) for the trading backtest, but not for the explanatory regressions.

## Variable definitions and formulas

Every variable is built point-in-time: on day t, use only information that was public on or before day t.

### Discount

For BDC i on day t, using the most recent NAV whose report date is on or before t:

```latex
D_{i,t} = \frac{P_{i,t}}{NAV_{i,\,\text{last known at } t}} - 1
```

Negative = discount. Store the age of the NAV (days since its report date) as a feature, because a stale NAV makes the discount less meaningful.

**Optional NAV nowcast (v1.5):** roll the last NAV forward with a liquid proxy for loan values, so the discount reflects estimated current asset value:

```latex
\widehat{NAV}_{i,t} = NAV_{i,\,\text{last}} \times \left(1 + \beta_i^{loan} \cdot R^{loan}_{\text{since last NAV}}\right)
```

where R is the leveraged-loan index or ETF return since the NAV date and the beta is estimated from history. The gap between the raw and nowcast discount helps separate mispricing from the market marking ahead of the manager.

### Implied probability of a cut (FedWatch method)

Fed funds futures settle at 100 minus the month's average effective fed funds rate, so the implied average rate for the meeting month is 100 minus the futures price. For a meeting on day d of a month with N days, with pre-meeting rate r\_pre taken from the prior month's contract:

```latex
r_{post} = \frac{r_{avg} - \frac{d}{N}\, r_{pre}}{1 - \frac{d}{N}}, \qquad p_{cut} = \frac{r_{pre} - r_{post}}{0.25}
```

This gives the probability of a 25 bp cut (values above 1 imply some chance of 50 bp). Chain it across meetings for later dates.

**Simpler expected-rate measure:** the change in the market-implied policy rate 12 months ahead (from SOFR futures or OIS), or the change in the 2-year Treasury yield as a first proxy. Call this the expected rate change.

### Rate-adjusted forward NII

Let S be the disclosed annual change in NII per share for a 100 bp rate move (from the 10-K/10-Q market risk table), r\_now the current SOFR, r\_fwd the market-implied SOFR 12 months ahead, and f the effective average loan floor:

```latex
NII^{fwd}_{i} = NII^{run\text{-}rate}_{i} + S_i \cdot \frac{\max(r^{fwd}, f_i) - \max(r^{now}, f_i)}{1\%}
```

Run-rate NII = the latest quarter's NII per share times 4 (or the trailing four quarters). If disclosures give a table at several shock sizes (e.g. down 100, down 200), interpolate instead of using a single S.

### Dividend coverage

```latex
C_{i,t} = \frac{NII^{fwd}_{i,t}}{\text{annualized regular dividend}_{i,t}}
```

Below 1.0 means the regular dividend is not covered at the implied rate path. Also track current coverage (latest NII / latest dividend) and the change between the two, which is the rate-implied deterioration the market may not have priced.

### Rate-sensitivity features

- NII rate beta = S / run-rate NII (percent change in NII per 100 bp).
- Share of liabilities that are fixed-rate.
- Distance of current SOFR above the average floor.
- Fee structure flag (internal vs. external) and incentive fee hurdle.

### Controls

Daily changes or returns in: HY credit spread, leveraged loan ETF, S&P 500, Russell 2000, VIX, BIZD (sector), regional banks. Plus NAV age, size (market cap), liquidity (dollar volume), institutional ownership share.

### Abnormal discount change (event studies)

```latex
AR_{i,t} = \Delta D_{i,t} - \left(\hat{\alpha}_i + \hat{\beta}_i' X_t\right)
```

where X holds the controls and the coefficients are estimated on a pre-event window (e.g. days -250 to -30). Cumulate from day -5 to day +60 to see when the reaction arrives.

## Modeling plan

Work in stages, each one a gate: do not build the trading strategy until stages 1 to 3 show there is something to trade.

### Stage 0: describe the data

- Plot the equal-weighted and cap-weighted average BDC discount over time against the 2Y yield, the HY spread and the implied 12-month-ahead rate.
- Show the cross-sectional spread of discounts (10th, 50th, 90th percentile) over time. This shows the "bifurcation" RiverNorth described.
- Tabulate dividend cuts per year and per rate regime.
- Sanity check: do discounts widen around known episodes (2015 to 2016 energy, March 2020, the 2024 to 2026 cuts)?

### Stage 1: contemporaneous panel regression (H1, H2)

Weekly frequency to cut daily noise. For BDC i in week t:

```latex
\Delta D_{i,t} = \alpha_i + \beta_1 \Delta E_t + \beta_2 (\Delta E_t \times Sens_{i,t-1}) + \gamma' X_t + \delta' Z_{i,t-1} + \varepsilon_{i,t}
```

- Change in expected rates = the rate-expectation measure (start with the 2Y yield).
- Sens = the NII rate beta or a rate-sensitivity score, lagged one quarter.
- X = market controls (HY spread change, loan ETF return, S&P return, VIX change).
- Z = firm controls (NAV age, size, liquidity, ownership).
- BDC fixed effects; standard errors robust to both cross-sectional and time correlation (Driscoll-Kraay, or clustered by firm and week).
- Run separately by regime (hiking, holding, cutting) because the thesis says the sign and size change.

### Stage 2: timing and lags (H3)

Use local projections (Jorda method): for each horizon h from 0 to 12 weeks, regress the cumulative discount change from t to t+h on the rate-expectation shock at t plus controls. Plot the coefficients with confidence bands. A coefficient that keeps growing after week 0 is evidence of a lag. Also run a simple distributed-lag regression with weeks t-1 to t-8.

Compare with the same exercise using HY spread shocks: if discounts respond instantly to credit news but slowly to rate news, that supports the "tedious math" story.

### Stage 3: event studies (H4)

**FOMC events.** Measure the rate surprise on each meeting day as the change in implied rates in a tight window (daily is fine for v1). Track cumulative abnormal discount changes from day -5 to day +60.

**Dividend cut events.** Collect every regular dividend cut with its declaration date. Split cuts into:

- **Predicted:** the forward coverage ratio was below 1.0 for at least one quarter before the announcement.
- **Surprise:** coverage looked fine beforehand.

If predicted cuts still produce large abnormal widening on the announcement date, the market did not price the public information: the core inefficiency.

### Stage 4: predictive signal (H5)

- Regress the discount change over the next 1, 3 and 6 months on today's forward coverage, change in forward coverage over the last month, the rate-sensitivity score and controls.
- Logit: probability of a dividend cut in the next two quarters on the same variables. Report out-of-sample AUC.

### Stage 5: strategy and backtest (H6)

- **Signal:** a score built from stage 4, e.g. change in forward coverage over the last month, or the residual discount (actual minus model-predicted) from a cross-sectional regression on fundamentals.
- **Portfolio:** monthly rebalance. Version A: long the best-scoring tercile, hedged with BIZD to remove sector beta. Version B: long best tercile, short worst tercile (only names that can be borrowed).
- **Execution assumptions:** trade at next day's close after the signal date; transaction costs from observed bid-ask spreads plus slippage; borrow costs for shorts; test sensitivity to doubling costs.
- **Evaluation:** walk-forward (fit on an expanding window, trade the next year, roll). Report annualized return, volatility, Sharpe, max drawdown, turnover, hit rate, and alpha from a regression on BIZD, HY bonds, leveraged loans and the S&P 500. Show results by year and by rate regime.
- **Benchmarks:** equal-weighted BDC basket, BIZD, and a naive "buy the widest discounts" strategy. The model must beat the naive discount strategy to justify its complexity.

## Pitfalls and validation rules

Most backtests that look great are wrong because of the first three items below. Treat these as hard rules for the codebase.

| Pitfall | Why it matters here | Rule |
| --- | --- | --- |
| Look-ahead bias | NAV for Q3 is not known on Sept 30; it is reported weeks later. Using it early makes discounts look predictive when they aren't | Every fundamental row carries a `known_date` (filing or release date). All joins are as-of joins on `known_date <= t` |
| Survivorship bias | BDCs that blew up, merged or were acquired at a discount disappear from current ticker lists | Build the universe from historical filings, keep dead names with their final prices |
| Overfitting | Only a handful of rate cycles; many possible signals and parameters | Fix the hypothesis list before testing; hold out the most recent period untouched until the end; report every variant tried |
| Confounding with credit | Cuts often coincide with recessions and widening spreads | Always control for HY spread and loan prices; test inside regimes; compare soft-landing cuts vs. recession cuts |
| Stale NAV | The discount is measured against an old number | Include NAV age as a control; test with the NAV nowcast |
| Price leading NAV | A wide discount may correctly forecast a NAV markdown | Test whether discounts close via price rising or via NAV falling; only the first is profit |
| Dividend handling | Large dividends distort price-based returns and discounts around ex-dates | Use total-return prices for returns; compute discounts on raw price vs. NAV; watch ex-date effects |
| Corporate actions | Mergers, rights offerings, reverse splits, specials | Flag and handle explicitly; exclude event windows if needed |
| Small, illiquid universe | Costs and capacity can erase paper alpha | Liquidity filter in the backtest; realistic spreads, slippage and borrow costs; report capacity |
| Correlated errors | All BDCs move together week to week | Use Driscoll-Kraay or two-way clustered standard errors, never plain OLS errors |
| Multiple testing | Many horizons, signals and subsamples | Adjust or at least report how many tests were run; favor results that hold across horizons |

**Definition of done for a result:** it holds out of sample, survives realistic costs, has the predicted sign, and has an economic story that matches the channel in the thesis.

## Repo layout and build milestones

Suggested Python project. The layout separates raw downloads, cleaned point-in-time tables, features and models, so look-ahead bugs are easy to find.

```
bdc-rates/
  README.md              project brief (copy of this doc's first sections)
  pyproject.toml         pandas, numpy, statsmodels, linearmodels, yfinance,
                         requests, pyarrow, matplotlib, scikit-learn
  config/
    universe.yaml        tickers, CIKs, listing and delisting dates
    settings.yaml        sample dates, costs, rebalance frequency
  data/
    raw/                 untouched downloads (never edited)
    interim/             parsed but not merged
    processed/           point-in-time panels (parquet)
  src/bdc/
    ingest/              prices.py, edgar.py, fred.py, futures.py, dividends.py
    clean/               nav.py, nii.py, corporate_actions.py
    features/            discount.py, rate_expectations.py, coverage.py,
                         sensitivity.py, controls.py
    models/              panel.py, local_projections.py, event_study.py,
                         predictive.py
    backtest/            portfolio.py, costs.py, metrics.py
    utils/               asof_join.py, dates.py, logging.py
  notebooks/             00_explore, 01_panel, 02_lags, 03_events,
                         04_signal, 05_backtest
  tests/                 test_asof_join.py (no look-ahead), test_discount.py,
                         test_coverage.py
  reports/               figures and the final write-up
```

### Milestones

- [ ] **M1: Universe and prices.** List every exchange-listed BDC in the sample with CIK, ticker history and listing and delisting dates. Download daily prices and total-return series.
- [ ] **M2: Fundamentals point-in-time.** Pull NAV per share, NII per share and dividends from EDGAR XBRL with filing dates. Write and test the as-of join. Spot-check 5 BDCs by hand against press releases.
- [ ] **M3: Discount panel.** Build the daily and weekly discount panel with NAV age. Reproduce Stage 0 charts.
- [ ] **M4: Rate expectations.** Start with the 2Y yield, then build implied cut probability and the 12-month-ahead implied rate from futures. Validate against CME FedWatch on a few known dates.
- [ ] **M5: Controls.** HY spread, loan ETF, S&P, Russell 2000, VIX, BIZD, KRE.
- [ ] **M6: Rate sensitivity.** Hand-collect NII sensitivity tables for the 10 largest BDCs first, then extend. Compute forward NII and forward coverage.
- [ ] **M7: Stages 1 and 2.** Panel regressions and local projections. Gate: is there a significant rate effect, and is there any lag?
- [ ] **M8: Stage 3.** FOMC and dividend-cut event studies, predicted vs. surprise cuts.
- [ ] **M9: Stage 4.** Predictive regressions and cut logit, out of sample.
- [ ] **M10: Stage 5.** Backtest with costs, walk-forward, benchmarks, regime breakdown.
- [ ] **M11: Write-up.** Findings, charts, limitations, next steps (v2: loan-level NAV re-marking from schedules of investments).

### Instructions for Claude Code

- Start at M1 and do not skip the as-of join test in M2.
- Keep raw data immutable; every transform is a script, not a manual edit.
- Log every regression specification tried to a results table, including failures.
- Ask before buying any paid data; build with free sources and proxies first.

## Open questions and decisions

- **Sample start:** 2012 (more BDCs, includes the 2015 to 2018 hikes) or 2008 (includes the crisis but fewer names and messier data)?
- **Rate measure:** is the 2Y yield good enough, or is paid futures history (CME DataMine) worth it once the pipeline works?
- **Frequency:** weekly for regressions is the default; is daily needed for the FOMC event study?
- **Strategy form:** long-only hedged with BIZD (simpler, no borrow issues) or true long/short?
- **Universe filter:** minimum market cap or dollar volume for the backtest; which threshold?
- **Dividend definition:** regular dividend only, or include supplemental and special dividends in coverage? Many BDCs now pay a base plus a variable supplemental.
- **NAV nowcast:** include in v1 or leave for v1.5?
- **Software exposure:** worth hand-tagging each BDC's share of software loans to test the "SaaSpocalypse" effect separately from rates?
- **Goal of the output:** class project, portfolio piece for recruiting, or something to trade personally? This changes how much rigor and write-up polish to aim for.

## Glossary and sources

| Term | Meaning in this project |
| --- | --- |
| Abnormal return / change | The part of a move not explained by market controls |
| As-of join | Joining each date to the latest record public on or before that date |
| Basis point (bp) | 0.01 percentage point |
| BDC | Listed 1940 Act fund lending to private middle-market companies |
| BIZD | VanEck BDC Income ETF, used as the sector benchmark and hedge |
| CEF | Closed-end fund; shares trade on an exchange, no redemptions |
| Coverage | Forward NII divided by the regular dividend; below 1.0 = not covered |
| Discount | Price / NAV minus 1 |
| Driscoll-Kraay errors | Standard errors robust to correlation across firms and over time |
| Fed funds futures | CME contracts that settle on the month's average fed funds rate; used to infer expected Fed moves |
| Floor (SOFR floor) | Minimum base rate written into a loan |
| HY OAS | High-yield bond spread over Treasuries; credit-risk control |
| Level 3 | Assets valued with models because no market price exists |
| Local projections | Regressions at each future horizon to trace how a shock plays out over time |
| Look-ahead bias | Using information in a backtest before it was public |
| NAV | Net asset value per share |
| NII | Net investment income: interest and fees minus interest, fees and expenses |
| Non-accrual | A loan that has stopped paying and no longer counts as income |
| PIK | Payment-in-kind interest, added to the loan balance instead of paid in cash |
| RIC | Regulated investment company tax status; requires distributing 90%+ of income |
| ROE | Return on equity; here usually NII / NAV |
| SOFR | Secured Overnight Financing Rate, the floating benchmark for BDC loans |
| Survivorship bias | Testing only on firms that still exist today |
| Walk-forward | Fit on past data, test on the next period, roll forward |

### Sources

- [RiverNorth Market Perspectives: CEFs and BDCs (episode page)](https://www.rivernorth.com/market-perspectives-closed-end-funds-business-development-companies/)
- [RiverNorth transcript (PDF)](https://www.rivernorth.com/wp-content/uploads/RiverNorth-Market-Perspectives-Transcript_Final.pdf)
- [RiverNorth visual summary (PDF)](https://www.rivernorth.com/wp-content/uploads/RiverNorth_CEF_BDC_Infographic-.pdf)
- [Companion summary doc of the episode](https://claude.ai/artifact/UqWmdnrpgpmwx4XPM4p7JM)

Data source names and series IDs in the data plan are from general knowledge and should be verified when building M1 to M5.
