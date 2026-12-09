"""M8 / H4: dividend-cut event study, predicted vs surprise cuts.

Events: regular-dividend cuts 2012-2024 with an EDGAR announcement date
(scripts/build_cut_events.py, hand-reviewed). Day 0 = filing date of the
announcement (first trading day on or after it).
Predicted cut: forward coverage (M6: rate-adjusted forward NII / regular dividend)
had a median below 1.0 over the 13 weeks before the announcement, using only
weekly values dated before day 0. Surprise: median >= 1.0. A second split uses
current coverage (latest NII / dividend) the same way.
Abnormal returns vs the leave-one-out BDC sector, SPY and HYG (study.py).
"""
from __future__ import annotations

import sys

import matplotlib
import numpy as np
import pandas as pd
import statsmodels.api as sm

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, "src")
from bdc.events.study import car_table, daily_returns, summarize  # noqa: E402
from bdc.utils.paths import PROCESSED, REPORTS  # noqa: E402

OUT = REPORTS / "m8"


def pre_coverage(ev: pd.DataFrame) -> pd.DataFrame:
    cov = pd.read_parquet(PROCESSED / "coverage_weekly.parquet")
    rows = []
    for e in ev.itertuples():
        w = cov[(cov.cik == e.cik) & (cov.date < e.day0) & (cov.date >= e.day0 - pd.Timedelta(days=91))]
        rows.append(dict(cov_fwd_pre=w.cov_fwd.median(), cov_now_pre=w.cov_now.median(),
                         d_cov_pre=w.d_cov.median(), n_cov_weeks=w.cov_fwd.notna().sum()))
    return pd.DataFrame(rows, index=ev.index)


def log(rows, tag, s, note):
    with open(REPORTS / "spec_log.csv", "a") as f:
        for r in s.itertuples():
            f.write(f"{pd.Timestamp.today().date()},M8,H4,cut_car_{tag}_{r.window.replace(",", ";")},CAR {r.window.replace(",", ";")} (pct),"
                    f"event dummy,2012-2024 cuts,daily,cross-sectional t,{r.n},mean={r.mean_car_pct:.3f},"
                    f"{r.t:.2f},,{note}\n")


def main():
    ev = pd.read_parquet(PROCESSED / "dividend_cuts.parquet")
    ev = ev[(ev.status == "ok") & ~ev.holdout].copy()
    r, c, disc = daily_returns()
    td = r.index
    ev["day0"] = [td[td.searchsorted(d)] for d in ev.announce_date]
    ev = ev.join(pre_coverage(ev))
    ev["group_fwd"] = np.select([ev.cov_fwd_pre < 1, ev.cov_fwd_pre >= 1], ["predicted", "surprise"], "no_coverage")
    ev["group_now"] = np.select([ev.cov_now_pre < 1, ev.cov_now_pre >= 1], ["predicted", "surprise"], "no_coverage")
    ar = car_table(ev, r, c, model="sector", window=(-20, 60))
    ar_mkt = car_table(ev, r, c, model="market", window=(-20, 60))
    ev = ev.loc[ar.index]
    # discount level just before the announcement (day -2), for context
    ev["disc_pre"] = [disc[e.cik].loc[:e.day0].iloc[-3] if e.cik in disc else np.nan for e in ev.itertuples()]

    out = []
    s = summarize(ar)
    s.insert(0, "group", "all")
    out.append(s)
    log(out, "all", s, "sector model")
    sm_ = summarize(ar_mkt)
    sm_.insert(0, "group", "all (market model)")
    out.append(sm_)
    for col in ("group_fwd", "group_now"):
        for g in ("predicted", "surprise"):
            idx = ev.index[ev[col] == g]
            if len(idx) < 3:
                continue
            s = summarize(ar.loc[idx])
            s.insert(0, "group", f"{col}={g}")
            out.append(s)
            log(out, f"{col}_{g}", s, "sector model")
    res = pd.concat(out)
    res.to_csv(OUT / "cut_event_cars.csv", index=False)

    # cross-section: announcement CAR on pre-announcement coverage and cut size
    ev["car_m1_p1"] = ar[[-1, 0, 1]].sum(axis=1) * 100
    ev["car_2_60"] = ar[[k for k in range(2, 61)]].sum(axis=1, min_count=30) * 100
    ev["car_m20_m2"] = ar[[k for k in range(-20, -1)]].sum(axis=1, min_count=10) * 100
    xs = []
    for y in ("car_m20_m2", "car_m1_p1", "car_2_60"):
        d = ev[[y, "cov_fwd_pre", "cut_pct"]].dropna()
        d = d[d.cov_fwd_pre.between(0, 3)]
        m = sm.OLS(d[y], sm.add_constant(d[["cov_fwd_pre", "cut_pct"]])).fit(cov_type="HC1")
        xs.append(dict(dependent=y, n=int(m.nobs), b_cov_fwd=m.params.cov_fwd_pre, t_cov_fwd=m.tvalues.cov_fwd_pre,
                       b_cut_pct=m.params.cut_pct, t_cut_pct=m.tvalues.cut_pct, r2=m.rsquared))
    xs = pd.DataFrame(xs)
    xs.to_csv(OUT / "cut_car_cross_section.csv", index=False)
    ev.drop(columns=["snippet", "pre_snippet"], errors="ignore").to_csv(OUT / "cut_events_used.csv", index=False)

    pd.set_option("display.width", 200)
    print(ev.groupby("group_fwd").size(), ev.groupby("group_now").size())
    print(res.round(2).to_string())
    print(xs.round(3).to_string())

    # figure: mean CAR path by group
    fig, ax = plt.subplots(figsize=(8, 4.5))
    days = list(range(-20, 61))
    for lab, idx, col in (("all cuts", ev.index, "#4d4d4d"),
                          ("predicted (fwd coverage < 1)", ev.index[ev.group_fwd == "predicted"], "#2a6fdb"),
                          ("surprise (fwd coverage >= 1)", ev.index[ev.group_fwd == "surprise"], "#d9822b")):
        a = ar.loc[idx, days].fillna(0).cumsum(axis=1).mean() * 100
        ax.plot(days, a.values, lw=2, color=col, label=f"{lab}, n={len(idx)}")
    ax.axvline(0, color="#1f1f1f", lw=0.8)
    ax.axhline(0, color="#1f1f1f", lw=0.8)
    ax.set_xlabel("trading days from the announcement", fontsize=9)
    ax.set_ylabel("mean cumulative abnormal return, %", fontsize=9)
    ax.set_title("BDC dividend-cut announcements 2012-2024: abnormal return vs BDC sector, SPY, HYG",
                 fontsize=10, loc="left")
    ax.legend(frameon=False, fontsize=8, loc="lower left")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.grid(axis="y", color="#d9d9d9", lw=0.5)
    fig.tight_layout()
    fig.savefig(REPORTS / "figures" / "m8_dividend_cut_car.png", dpi=150)


if __name__ == "__main__" and "--placebo" not in sys.argv:
    main()


def placebo():
    """Earnings releases of BDCs with forward coverage < 1 that did NOT cut within 120 days:
    the baseline reaction to a weak-coverage earnings day without a cut."""
    nav = pd.read_parquet(PROCESSED / "nav_pit.parquet")
    rel = nav[nav.release_date.notna()][["cik", "release_date"]].drop_duplicates()
    rel = rel[(rel.release_date >= "2012-06-01") & (rel.release_date <= "2024-12-31")]
    cuts = pd.read_parquet(PROCESSED / "dividend_cuts.parquet")
    near = rel.merge(cuts[["cik", "ex_date"]], on="cik", how="left")
    near = near[(near.ex_date - near.release_date).dt.days.abs() <= 120]
    rel = rel[~rel.set_index(["cik", "release_date"]).index.isin(near.set_index(["cik", "release_date"]).index)]
    r, c, _ = daily_returns()
    td = r.index
    rel = rel[rel.cik.isin(r.columns)].reset_index(drop=True)
    rel["day0"] = [td[min(td.searchsorted(d), len(td) - 1)] for d in rel.release_date]
    rel = rel.join(pre_coverage(rel))
    out = []
    for lab, sub in (("no cut, fwd coverage < 1", rel[rel.cov_fwd_pre < 1]),
                     ("no cut, fwd coverage >= 1", rel[rel.cov_fwd_pre >= 1])):
        ar = car_table(sub, r, c, model="sector", window=(-5, 60))
        s = summarize(ar)
        s.insert(0, "group", lab)
        out.append(s)
    res = pd.concat(out)
    res.to_csv(OUT / "placebo_release_cars.csv", index=False)
    print(res.round(2).to_string())


if __name__ == "__main__" and "--placebo" in sys.argv:
    placebo()
