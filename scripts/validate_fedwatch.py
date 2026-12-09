"""M4 check: our FedWatch-method odds vs CME FedWatch values reported in the press.

FedWatch history is not free, so the reference values come from news articles
(source URL per row). Press figures are snapshots at publication time, so the
comparison date is the last US close before publication. Our numbers here use
the free Yahoo front-month contract (last trade, not settlement), so only
meetings in the current calendar month can be checked.
Writes reports/m4_fedwatch_validation.csv.
"""
import pandas as pd

from bdc.features import rate_expectations as rx
from bdc.ingest import futures
from bdc.utils.paths import PROCESSED, REPORTS

REF = [
    # close_date, meeting, outcome described, reported prob of that outcome, source
    ("2015-12-04", "2015-12-16", "hike 25", 0.79, "https://www.businesstoday.in/markets/global-markets/story/federal-funds-futures-imply-79percent-chances-of-interest-rate-hike-55221-2015-12-07"),
    ("2018-12-18", "2018-12-19", "hike 25", 0.71, "https://investing.com/analysis/decision-time-rate-hike-looks-likely-today-despite-markets-struggles-200369599"),
    # quoted for "Tuesday" Jun 14 (pre-open), after the WSJ 75bp report on the evening of Jun 13,
    # so the first close that contains the news is Jun 14
    ("2022-06-14", "2022-06-15", "hike 75", 0.89, "https://www.investing.com/news/economy/markets-grow-unanimous-on-aggressive-fed-move-on-wednesday-2836806"),
    ("2024-09-17", "2024-09-18", "cut 50", 0.63, "https://investinglive.com/centralbank/most-analysts-expect-a-25bp-interest-rate-cut-from-the-federal-reserve-today-20240917"),
    ("2025-12-09", "2025-12-10", "cut 25", 0.90, "https://fortune.com/2025/12/10/fed-cut-interest-rates-2026"),
]


def prob_of(row, outcome: str) -> float:
    kind, size = outcome.split()
    size = float(size) * (1 if kind == "hike" else -1)
    lo, hi, p_hi = row["m1_outcome_lo_bp"], row["m1_outcome_hi_bp"], row["m1_p_outcome_hi"]
    return p_hi if size == hi else (1 - p_hi) if size == lo else 0.0


def main():
    fm = futures.yahoo_front_month()
    dates = pd.DatetimeIndex(sorted({r[0] for r in REF}))
    yh = rx.fedwatch_daily(fm[fm.date.isin(dates)], dates, n_meetings=1).set_index("date")
    ours = pd.read_parquet(PROCESSED / "rate_expectations_daily.parquet").set_index("date")
    rows = []
    for d, mtg, outcome, ref_p, src in REF:
        o = ours.loc[pd.Timestamp(d)]
        assert o["m1_meeting"] == pd.Timestamp(mtg), (d, o["m1_meeting"])
        p = prob_of(o, outcome)
        rows.append(dict(close_date=d, meeting=mtg, outcome=outcome, fedwatch_reported=ref_p, ours=round(p, 3),
                         diff_pts=round((p - ref_p) * 100, 1), our_exp_change_bp=round(o["m1_exp_change_bp"], 1),
                         ours_yahoo=round(prob_of(yh.loc[pd.Timestamp(d)], outcome), 3),
                         fut_source=o["fut_source"], source=src))
    out = pd.DataFrame(rows)
    out.to_csv(REPORTS / "m4_fedwatch_validation.csv", index=False)
    print(out.drop(columns="source").to_string(index=False))
    print(f"mean abs diff: {out.diff_pts.abs().mean():.1f} pts")


if __name__ == "__main__":
    main()
