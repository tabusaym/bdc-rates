"""Stage 0 descriptive charts (M3). Credit BDCs only; venture BDCs excluded.

FRED series are cached under data/raw/fred_stage0/<id>_<pull_date>.csv (kept
separate from the M4/M5 rate and control ingest, which owns data/raw/fred/).
Only two y-axes never share a panel: each measure gets its own panel.
"""
import datetime as dt
import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import requests

from bdc.utils.paths import PROCESSED, RAW, REPORTS

FIG = REPORTS / "figures"
BLUE, ORANGE, AQUA, GRAY, TXT, TXT2 = "#257de0", "#f47230", "#00b894", "#efefef", "#191919", "#666666"
EPISODES = [("2015-06-01", "2016-02-29", "Energy / HY selloff"), ("2020-02-20", "2020-04-30", "COVID"),
            ("2022-03-16", "2023-07-26", "Fed hikes"), ("2024-09-18", "2025-12-31", "Fed cuts")]


def fred(series: str) -> pd.Series:
    d = RAW / "fred_stage0"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{series}_{dt.date.today().isoformat()}.csv"
    if not f.exists():
        f.write_bytes(requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}", timeout=60).content)
    s = pd.read_csv(f, na_values=".")
    s.columns = ["date", series]
    return s.set_index(pd.to_datetime(s["date"]))[series].astype(float)


def style(ax):
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.spines["left"].set_color("#cccccc"); ax.spines["bottom"].set_color("#cccccc")
    ax.tick_params(colors=TXT2, labelsize=8)
    ax.grid(axis="y", color="#eeeeee", linewidth=0.8)
    for a, b, _ in EPISODES:
        ax.axvspan(pd.Timestamp(a), pd.Timestamp(b), color=GRAY, zorder=0)


w = pd.read_parquet(PROCESSED / "discount_weekly.parquet")
w = w[(w.category == "credit") & w.discount.notna() & (w.date >= "2012-01-01")]
agg = w.groupby("week_end").discount.agg(mean="mean", p10=lambda s: s.quantile(0.1), p50="median",
                                     p90=lambda s: s.quantile(0.9), n="size")
agg.to_csv(REPORTS / "stage0_weekly_discount_summary.csv")
dgs2 = fred("DGS2").resample("W-FRI").last()["2012":]
hy = fred("BAA10Y").resample("W-FRI").last()["2012":]  # ICE HY OAS on FRED is truncated to ~3 years; Baa-Treasury spread has full history

fig, axes = plt.subplots(3, 1, figsize=(10, 8.5), sharex=True, gridspec_kw={"height_ratios": [2.2, 1, 1]})
ax = axes[0]; style(ax)
ax.fill_between(agg.index, agg.p10 * 100, agg.p90 * 100, color="#cce3fd", linewidth=0, label="10th-90th percentile")
ax.plot(agg.index, agg.p50 * 100, color=BLUE, lw=2, label="Median")
ax.plot(agg.index, agg["mean"] * 100, color=ORANGE, lw=1.2, label="Equal-weighted mean")
ax.axhline(0, color="#999999", lw=0.8)
ax.set_ylabel("Price / NAV - 1 (%)", color=TXT2, fontsize=9)
ax.set_title("Listed credit BDCs: discount to last public NAV, weekly", loc="left", color=TXT, fontsize=11)
ax.legend(frameon=False, fontsize=8, loc="lower left", ncol=3)
for a, b, lab in EPISODES:
    ax.text(pd.Timestamp(a), ax.get_ylim()[1], lab, fontsize=7, color=TXT2, va="top")
axes[1].plot(dgs2.index, dgs2, color=BLUE, lw=1.5); style(axes[1])
axes[1].set_ylabel("2Y Treasury (%)", color=TXT2, fontsize=9)
axes[1].set_ylim(0, max(6, float(dgs2.max()) + 0.5))
axes[2].plot(hy.index, hy, color=BLUE, lw=1.5); style(axes[2])
axes[2].set_ylabel("Baa - 10Y spread (%)", color=TXT2, fontsize=9)
axes[2].set_xlim(agg.index.min(), agg.index.max())
fig.text(0.01, 0.005, "Sources: EDGAR filings and 8-K releases (NAV, dated when public), Yahoo/Tiingo (prices), FRED (DGS2, BAA10Y). "
         f"Credit BDCs only; n = {int(agg.n.min())}-{int(agg.n.max())} per week. Shaded: episodes.", fontsize=7, color=TXT2)
fig.tight_layout(rect=(0, 0.02, 1, 1))
fig.savefig(FIG / "stage0_discount_vs_rates.png", dpi=160)

# dividend decreases per year: regular payment below 90% of trailing-4 median, not right after a special
dv = pd.read_parquet(PROCESSED / "dividends_ex.parquet")
u = pd.read_parquet(PROCESSED / "universe.parquet")[["cik", "category"]]
dv = dv.merge(u, on="cik")
dv = dv[(dv.category == "credit") & dv.in_window]
dv["decrease"] = dv.div_raw < 0.9 * dv.trail_med
cuts = dv[dv.decrease].groupby(dv.ex_date.dt.year).cik.nunique()
names = dv.groupby(dv.ex_date.dt.year).cik.nunique()
tab = pd.DataFrame({"bdcs_paying": names, "bdcs_with_decrease": cuts}).fillna(0).astype(int)
tab["share"] = (tab.bdcs_with_decrease / tab.bdcs_paying).round(3)
tab.to_csv(REPORTS / "stage0_dividend_decreases_by_year.csv")
fig, ax = plt.subplots(figsize=(10, 3.2))
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
ax.tick_params(colors=TXT2, labelsize=8); ax.grid(axis="y", color="#eeeeee", linewidth=0.8); ax.set_axisbelow(True)
ax.set_xticks(tab.index)
ax.bar(tab.index, tab.share * 100, color=BLUE, width=0.7)
for x, y, k in zip(tab.index, tab.share * 100, tab.bdcs_with_decrease):
    ax.text(x, y + 0.8, str(k), ha="center", fontsize=7, color=TXT2)
ax.set_ylabel("% of paying BDCs", color=TXT2, fontsize=9)
ax.set_title("Credit BDCs with at least one dividend below 90% of their trailing median (screen, by ex-date year)", loc="left", fontsize=10, color=TXT)
fig.text(0.01, 0.01, "Labels: number of BDCs. Screen also catches the end of supplemental dividends; declaration-date cut events come in M8.", fontsize=7, color=TXT2)
fig.tight_layout(rect=(0, 0.04, 1, 1)); fig.savefig(FIG / "stage0_dividend_decreases.png", dpi=160)

# episodes: change in median discount
rows = []
for a, b, lab in EPISODES:
    s = agg.p50
    pre = s[:pd.Timestamp(a)].iloc[-1]; low = s[pd.Timestamp(a):pd.Timestamp(b)].min(); end = s[:pd.Timestamp(b)].iloc[-1]
    rows.append(dict(episode=lab, start=a, end=b, median_disc_start=round(pre, 3), trough=round(low, 3), at_end=round(end, 3)))
ep = pd.DataFrame(rows); ep.to_csv(REPORTS / "stage0_episodes.csv", index=False)
print(ep.to_string()); print(tab.to_string())
print(agg.iloc[[0, -1]].round(3).to_string())
