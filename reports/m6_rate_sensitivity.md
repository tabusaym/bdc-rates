# M6: Rate sensitivity (Item 7A) — data notes

Built 2026-12-09. Every number here is tied to an EDGAR filing and keyed by its
**filing date** (the point-in-time known date). Use `bdc.features.sensitivity.asof`,
which only counts a filing from the day after it was filed.

## Pipeline

| Step | Script | Output |
| --- | --- | --- |
| 1. Download every 10-Q/10-K primary doc since 2011-07 | `scripts/fetch_sensitivity_docs.py [--all\|TICKER..]` | `data/raw/edgar/docs/` (21 GB, not committed, re-downloadable) |
| 2. Cut out the market-risk section (10-K Item 7A / 10-Q Item 3), tables flattened to `a \| b` rows | `scripts/extract_item7a.py` | `data/raw/edgar/item7a/<TICKER>/<filed>_<acc>.txt` + `index.csv` (committed) |
| 3. Cover-page shares outstanding (for per-share figures) | `scripts/extract_cover_shares.py` | `data/raw/edgar/item7a/cover_shares.csv` |
| 4. Parse tables / sentences, check units | `scripts/parse_sensitivity.py` | `data/processed/rate_sensitivity_rows.csv` (one row per shock), `rate_sensitivity_filings.csv` (one row per filing, with `qc`) |
| 5. Features per filing | `scripts/build_sensitivity_features.py` | `data/processed/rate_sensitivity_features.csv` |

Manual fixes go in `config/sensitivity_overrides.yaml` keyed by accession
(`rows`, `unit_mult`, `horizon`, `cover_shares`, `facts`, `no_table`, `note`);
none were needed yet.

## What is collected

* **Sensitivity table**: every disclosed shock (e.g. -200 … +300 bp) with the change
  in interest income, interest expense and NII, annualised, in $ thousands and per share.
  Expense is normalised to "+ = expense rises". Where a filing shows a second,
  comparative table (prior period), only the first (current) one is kept.
* **Percent-only tables** (NMFC, CION and others; OXSQ gives % of investment income, so it is not used): the % change in NII is
  kept as `pct`; `beta_up100_pct` / `beta_dn100_pct` in the features. Per-share S
  for these needs M2's run-rate NII (S = beta × NII).
* **Sentence-only disclosures** (SLRC/SUNS "a hypothetical one percent increase …
  would increase NII by fourteen cents per share", CSWC, ICMB): parsed into the
  same rows, `source = prose`.
* **Floors**: `pct_floating_with_floor` (ARCC, TSLX, HTGC…) and `avg_floor_pct`
  (stated by GBDC, OBDC; OCSL's floor-bucket table is averaged at bucket midpoints).
* **Fixed-rate debt**: stated share where given (MAIN); otherwise implied:
  floating debt ≈ 100 × (expense change for +100 bp), over total debt from XBRL
  `LongTermDebt` (only tagged from ~2022). Check: MAIN 2026-09 implied 69.3% vs stated 69%.
  For earlier years use `liability_offset` = expense change / income change, which
  measures the same thing without a total-debt figure.

## Quality checks (column `qc`)

* **Units**: the stated unit is checked against shares outstanding (|income change
  per 100 bp| must be $0.002–$2.00 per share). This caught OBDC labelling
  thousands as "$ in millions" in 16 filings (2017, 2022-2025) → `unit_corrected`.
  Missing units take the company's previous unit when it passes (`unit_from_prior`).
* `level_table`: FSK 2011-12 showed NII *levels* under each scenario, not changes; excluded.
* `no_table`: section exists but has no quantitative disclosure (e.g. PSEC 2011-2016,
  MAIN 2011-2014 "a 1% change would not have a material effect", HTGC 2011-2013).
* `refers_to_prior`: "no material change since the 10-K"; `asof` carries the earlier table forward.
* `review` (features): |S| > $1/share per 100 bp. Real for high-priced PFX; likely a unit
  slip for RAND 2023+ and LIEN 2025. Anything > $5 is dropped (2 filings: TCPC 2021-08, TRIN 2020-05).
* HTGC only discloses up to +75 bp; S at +100 is extrapolated (`s_up100_extrap`).

## Coverage

2284 of 3,473 filings usable; 65 of 74 companies. Top 10: 516 of 576. No usable
data: venture/equity BDCs (EQS, NSLR, RVII, SVVC, TINY, XRDC; already excluded from
the main analysis), Medallion (MFIN), MVC and ABDC (qualitative text only).

| ticker   |   filings |   usable |   from_prose | first_usable   | last_usable   |
|:---------|----------:|---------:|-------------:|:---------------|:--------------|
| ARCC     |        62 |       62 |            0 | 2011-08-04     | 2026-10-27    |
| NMFC     |        62 |       62 |            0 | 2011-08-11     | 2026-11-02    |
| OCSL     |        62 |       61 |            0 | 2011-11-29     | 2026-11-17    |
| SLRC     |        62 |       61 |           55 | 2011-08-02     | 2026-11-03    |
| TSLX     |        62 |       60 |            0 | 2012-03-22     | 2026-11-03    |
| TCPC     |        60 |       59 |            0 | 2012-08-09     | 2026-11-05    |
| GBDC     |        62 |       58 |            0 | 2012-08-06     | 2026-11-17    |
| FSK      |        62 |       58 |            0 | 2012-08-14     | 2026-11-05    |
| CION     |        58 |       56 |            0 | 2013-03-27     | 2026-11-05    |
| PFX      |        61 |       56 |            0 | 2012-12-10     | 2026-08-05    |
| PFLT     |        63 |       55 |            0 | 2013-08-08     | 2026-11-23    |
| PNNT     |        63 |       55 |            0 | 2013-08-07     | 2026-11-23    |
| OFS      |        57 |       55 |            0 | 2013-03-26     | 2026-10-30    |
| HTGC     |        62 |       55 |            1 | 2013-05-02     | 2026-10-29    |
| SCM      |        56 |       53 |           19 | 2013-11-12     | 2026-11-09    |
| MRCC     |        53 |       53 |            0 | 2013-03-08     | 2026-03-05    |
| CGBD     |        55 |       53 |            0 | 2013-11-08     | 2026-11-05    |
| WHF      |        56 |       52 |            0 | 2014-03-12     | 2026-11-09    |
| TPVG     |        51 |       51 |            0 | 2014-05-14     | 2026-11-04    |
| GSBD     |        48 |       48 |            0 | 2015-05-14     | 2026-11-05    |
| MSIF     |        60 |       48 |            0 | 2015-08-10     | 2026-11-06    |
| CCAP     |        48 |       47 |            0 | 2015-11-16     | 2026-11-09    |
| MAIN     |        62 |       47 |            0 | 2015-05-08     | 2026-11-06    |
| ICMB     |        51 |       45 |           45 | 2014-05-14     | 2025-11-12    |
| HRZN     |        62 |       44 |            0 | 2016-03-08     | 2026-11-05    |
| PSEC     |        67 |       44 |            0 | 2016-08-29     | 2026-11-04    |
| OBDC     |        43 |       43 |            0 | 2016-08-10     | 2026-11-04    |
| LRFC     |        49 |       43 |            0 | 2015-03-04     | 2025-05-08    |
| FCRD     |        46 |       41 |            3 | 2012-11-06     | 2022-11-08    |
| BCSF     |        40 |       40 |            0 | 2017-03-29     | 2026-11-09    |
| MFIC     |        61 |       37 |            0 | 2013-08-08     | 2022-08-02    |
| FSKR     |        37 |       34 |            0 | 2013-03-26     | 2021-05-10    |
| OTF      |        33 |       33 |            0 | 2018-11-07     | 2026-11-04    |
| BKCC     |        53 |       32 |            0 | 2016-07-27     | 2024-03-05    |
| FDUS     |        62 |       32 |            0 | 2019-02-28     | 2026-11-05    |
| SAR      |        62 |       31 |            0 | 2019-05-14     | 2026-10-06    |
| GECC     |        42 |       28 |            0 | 2017-03-30     | 2026-11-02    |
| OCSI     |        30 |       28 |            0 | 2014-02-13     | 2021-02-04    |
| BXSL     |        32 |       28 |            0 | 2019-03-18     | 2026-11-04    |
| MSDL     |        28 |       27 |            0 | 2020-05-08     | 2026-11-05    |
| NCDL     |        27 |       27 |            0 | 2020-05-07     | 2026-11-03    |
| PSBD     |        27 |       27 |            0 | 2020-05-15     | 2026-11-04    |
| TRIN     |        27 |       26 |            0 | 2020-08-12     | 2026-11-04    |
| BCIC     |        63 |       26 |            0 | 2015-03-31     | 2021-11-04    |
| GARS     |        30 |       25 |            0 | 2014-08-06     | 2020-08-10    |
| SUNS     |        43 |       24 |           18 | 2011-08-02     | 2022-03-01    |
| KBDC     |        24 |       23 |            0 | 2021-05-17     | 2026-11-05    |
| ACAS     |        22 |       22 |            0 | 2011-08-03     | 2016-11-03    |
| GLAD     |        62 |       21 |            0 | 2011-11-14     | 2026-11-17    |
| ACSF     |        18 |       18 |            0 | 2014-05-15     | 2018-08-07    |
| GAIN     |        62 |       18 |            0 | 2012-05-21     | 2026-11-09    |
| LIEN     |        19 |       17 |            0 | 2022-08-12     | 2026-11-12    |
| BBDC     |        62 |       17 |            0 | 2022-11-10     | 2026-11-05    |
| OBDE     |        17 |       17 |            0 | 2020-11-12     | 2024-11-06    |
| MCGC     |        17 |       17 |            0 | 2011-08-04     | 2015-07-28    |
| CSWC     |        62 |       15 |            0 | 2023-05-23     | 2026-11-02    |
| NEWT     |        50 |       15 |            0 | 2023-05-11     | 2026-11-06    |
| RAND     |        62 |       13 |            0 | 2023-11-06     | 2026-11-04    |
| HCAP     |        33 |       12 |           12 | 2016-05-10     | 2019-11-07    |
| CCT      |        30 |       12 |            0 | 2016-03-21     | 2018-11-08    |
| FULL     |        23 |        6 |            0 | 2015-05-11     | 2016-09-28    |
| OHAI     |        34 |        4 |            0 | 2016-03-15     | 2019-03-21    |
| RWAY     |        43 |        3 |            0 | 2026-03-12     | 2026-08-06    |
| AFCG     |        23 |        3 |            0 | 2026-05-07     | 2026-11-05    |
| OXSQ     |        62 |        1 |            0 | 2018-03-01     | 2018-03-01    |
| ABDC     |        24 |        0 |            0 |                |               |
| MVC      |        37 |        0 |            0 |                |               |
| MFIN     |        62 |        0 |            0 |                |               |
| EQS      |        79 |        0 |            0 |                |               |
| NSLR     |        62 |        0 |            0 |                |               |
| RVII     |         2 |        0 |            0 |                |               |
| SVVC     |        70 |        0 |            0 |                |               |
| TINY     |        23 |        0 |            0 |                |               |
| XRDC     |        27 |        0 |            0 |                |               |

## Forward NII (src/bdc/features/sensitivity.py)

`forward_nii(nii_run_rate_ps, curve, r_base, r_now, r_fwd)` reads the table at a
shock of (rate − base rate on the table's balance-sheet date), interpolating between
disclosed shocks; the table already embeds floors and the debt mix, so this replaces
the single-S formula. `forward_nii_linear` (S and an average floor) is the handoff
formula, for filings with one shock only. `coverage` = NII / regular dividend.
Not wired to real inputs yet: needs M2 run-rate NII and dividends, and M4 SOFR /
LIBOR history and 12-month forwards.

## Known limits

* Tables assume a static balance sheet and an instant parallel shift; most exclude
  incentive fees (PSEC also shows an after-fee column, kept as `net_after_fees`).
* Pre-2018 tables are LIBOR-based; SOFR afterwards. `r_base` must match the index the filing used.
* Shares are the cover-page count (a few weeks after period end), not the weighted average.

## Forward NII and coverage panel (wired 2026-12-09)

`scripts/build_coverage.py` -> `data/processed/coverage_weekly.parquet`, one row per
company-week of the M3 weekly panel (`src/bdc/features/coverage.py`). Inputs, all as-of
with `known_date < t`:

* run-rate NII = latest quarter's `nii_ps` × 4 (M2 `nii_pit`, `nii_ok` only)
* regular dividend = latest regular payment × 12 (median gap ≤ 45 days) or × 4.
  Regular = M2's non-irregular payments plus any the release calls
  regular/quarterly/monthly/base (M2 flags BXSL's 2022 quarterlies as irregular
  because of its specials); supplemental/special/additional excluded. Known at the
  declaration date where matched, else the ex-date.
* sensitivity = latest usable 7A table; filings flagged `review` are skipped
* r_base = M4 `r_now` on the table's balance-sheet date; r_now and r_fwd = M4
  `r_now` and `implied_12m` on t (market close)
* every per-share input is moved to date t's share basis using the split ratios

Columns: `nii_run_ps, div_annual_ps, cov_now, nii_fwd_ps, cov_fwd, d_cov` (fwd − now),
`d_nii_fwd_pct`, `method` (per_share / pct), `extrapolated`, `shock_now_bp`,
`shock_fwd_bp`, ages of the NII and the table.

Coverage (credit BDCs): current coverage on 80% of company-weeks, forward coverage on
66% (92% since 2023). The binding gap is M2's NII (72% of quarters; ARCC has none
before 2022), not the tables.
