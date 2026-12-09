"""M8: FOMC event study.

Rate surprise on each meeting = the decision-day change (close to close) in the
12M implied policy rate (fed funds futures), and in the 2Y yield as a check.
For every credit BDC and meeting: abnormal returns vs SPY and HYG (no sector
factor, so the sector-wide rate effect is kept), estimated on days -250..-30.
Per meeting, the cross-sectional mean CAR from day -1 to day h is regressed on
the surprise (one observation per meeting, HC1 errors). H4/H3 in event form:
does the reaction to a dovish surprise keep building after the meeting?
Scheduled and unscheduled meetings with a statement, 2012 to 2024 (holdout excluded).
"""
from __future__ import annotations

import sys

import matplotlib
import numpy as np
import pandas as pd
import statsmodels.api as sm
import yaml

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, "src")
from bdc.events.study import car_table, daily_returns  # noqa: E402
from bdc.utils.paths import CONFIG, PROCESSED, REPORTS  # noqa: E402

OUT = REPORTS / "m8"
OUT.mkdir(exist_ok=True)
HS = [0, 1, 2, 5, 10, 20, 30, 40, 60]


def meetings() -> pd.DataFrame:
    m = pd.DataFrame(yaml.safe_load(open(CONFIG / "fomc_calendar.yaml"))["meetings"])
    m = m[m.kind.isin(["scheduled", "unscheduled"]) & m.statement]
    m["decision"] = pd.to_datetime(m.decision)
    return m[(m.decision >= "2012-03-01") & (m.decision <= "2024-12-31")]


def main():
    r, c, _ = daily_returns()
    rates = pd.read_parquet(PROCESSED / "rate_expectations_daily.parquet").set_index("date")
    rates.index = pd.to_datetime(rates.index)
    m = meetings()
    tdays = r.index
    m["day0"] = [tdays[tdays.searchsorted(d)] for d in m.decision]  # Sunday 2020-03-15 -> Monday
    for col, name in (("implied_12m", "s_12m"), ("dgs2", "s_2y")):
        s = rates[col]
        m[name] = [s.loc[:d].iloc[-1] - s.loc[:d].iloc[-2] for d in m.day0]
    events = []
    for mt in m.itertuples():
        live = r.columns[r.loc[:mt.day0].tail(260).notna().sum() > 150]
        for cik in live:
            events.append(dict(cik=cik, day0=mt.day0, meeting=mt.decision))
    ev = pd.DataFrame(events)
    ar = car_table(ev, r, c, model="market", window=(-5, 60))
    ev = ev.loc[ar.index]
    rows = []
    cum = {h: ar[[k for k in range(-1, h + 1)]].sum(axis=1, min_count=1) for h in HS}
    per = pd.DataFrame({h: cum[h].groupby(ev.meeting).mean() for h in HS})
    per = per.join(m.set_index("decision")[["s_12m", "s_2y", "kind"]])
    per.to_csv(OUT / "fomc_meeting_cars.csv")
    for s in ("s_12m", "s_2y"):
        for h in HS:
            d = per[[h, s]].dropna()
            fit = sm.OLS(d[h] * 100, sm.add_constant(d[s])).fit(cov_type="HC1")
            rows.append(dict(surprise=s, h=h, b=fit.params[s], se=fit.bse[s], t=fit.tvalues[s],
                             p=fit.pvalues[s], n=int(fit.nobs)))
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "fomc_car_on_surprise.csv", index=False)
    with open(REPORTS / "spec_log.csv", "a") as f:
        for x in res.itertuples():
            if x.h in (1, 10, 30, 60):
                f.write(f"{pd.Timestamp.today().date()},M8,H4-FOMC,fomc_car_{x.surprise}_h{x.h},mean CAR[-1;{x.h}] "
                        f"(pct),{x.surprise},2012-2024 meetings,daily,HC1,{x.n},{x.surprise}={x.b:.3f},{x.t:.2f},"
                        f"p={x.p:.3f},market model SPY+HYG\n")
    print(res.pivot_table(index="h", columns="surprise", values=["b", "t"]).round(2))
    print("surprise SD (pp):", per.s_12m.std().round(3), per.s_2y.std().round(3), "meetings:", len(per))

    fig, ax = plt.subplots(figsize=(7, 4))
    d = res[res.surprise == "s_12m"]
    ax.fill_between(d.h, d.b - 1.96 * d.se, d.b + 1.96 * d.se, color="#2a6fdb", alpha=0.15, lw=0)
    ax.plot(d.h, d.b, color="#2a6fdb", lw=2, marker="o", ms=4)
    ax.axhline(0, color="#1f1f1f", lw=0.8)
    ax.set_xlabel("trading days after the FOMC decision", fontsize=9)
    ax.set_ylabel("% abnormal return per +1 pt surprise", fontsize=9)
    ax.set_title("BDC abnormal return (vs SPY, HYG) after FOMC surprises in the 12M implied rate\n"
                 f"{len(per)} meetings 2012-2024; shaded = 95% band", fontsize=10, loc="left")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.grid(axis="y", color="#d9d9d9", lw=0.5)
    fig.tight_layout()
    fig.savefig(REPORTS / "figures" / "m8_fomc_car.png", dpi=150)


if __name__ == "__main__":
    main()
