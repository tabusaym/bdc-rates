"""M10 / Stage 5: backtest with costs.

Usage:
  python scripts/m10_backtest.py            development sample 2013-03 to 2024-12
  python scripts/m10_backtest.py --holdout  the one-shot 2025-01 to latest test

The signals have no fitted parameters (ranks of a pre-registered variable), so a
walk-forward refit is not needed: every month uses only data public by its
signal date. The holdout run uses exactly the same code and settings; the
commit it ran from is written into the output.
"""
from __future__ import annotations

import subprocess
import sys

import matplotlib
import numpy as np
import pandas as pd
import statsmodels.api as sm

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, "src")
from bdc.backtest import engine as E  # noqa: E402
from bdc.models import panel  # noqa: E402
from bdc.utils.paths import REPORTS  # noqa: E402

OUT = REPORTS / "m10"
OUT.mkdir(exist_ok=True)
FACTORS = ["bizd_ret", "hyg_ret", "bkln_ret", "spy_ret"]


def alpha(r: pd.Series, c: pd.DataFrame) -> dict:
    """Monthly regression on BIZD, HY bonds, leveraged loans and the S&P 500 (Newey-West 3)."""
    m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    f = (1 + c[FACTORS].reindex(r.index).fillna(0)).groupby(r.index.to_period("M")).prod() - 1
    d = pd.concat([m.rename("y"), f], axis=1).dropna()
    fit = sm.OLS(d.y, sm.add_constant(d[FACTORS])).fit(cov_type="HAC", cov_kwds={"maxlags": 3})
    return dict(alpha_ann=fit.params.const * 12, alpha_t=fit.tvalues.const,
                **{f"beta_{k.split('_')[0]}": fit.params[k] for k in FACTORS})


def regimes(index) -> pd.Series:
    w = panel.weekly_rates()[["week_end", "regime"]]
    s = pd.Series(index, index=index)
    we = s.dt.to_period("W-FRI").dt.end_time.dt.normalize()
    return we.map(w.set_index("week_end").regime)


def main(holdout=False):
    start, end = ("2024-12-31", "2026-12-31") if holdout else ("2013-02-28", "2024-12-31")
    tag = "holdout" if holdout else "dev"
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    R, c, w = E.load_inputs()
    runs = {}
    runs["benchmark: EW credit BDCs (long only)"] = E.run(R, c, w, None, "L", start, end)
    runs["benchmark: EW credit BDCs - BIZD"] = E.run(R, c, w, None, "A", start, end)
    for sig in E.SIGNALS:
        for v in ("A", "B"):
            runs[f"{sig} | {v}"] = E.run(R, c, w, sig, v, start, end)
            if v == "A":
                runs[f"{sig} | A | 2x costs"] = E.run(R, c, w, sig, v, start, end, costs=E.Costs().scaled(2))
    bizd = c.bizd_ret.loc[runs["benchmark: EW credit BDCs - BIZD"][0].index]
    rows, by_year, by_reg = [], [], []
    for name, (r, logs) in runs.items():
        st = E.stats(r, logs)
        al = alpha(r, c) if len(r) > 60 else {}
        rows.append(dict(strategy=name, **st, **al))
        y = (1 + r).groupby(r.index.year).prod() - 1
        by_year.append(y.rename(name))
        rg = regimes(r.index)
        by_reg.append(r.groupby(rg.values).apply(lambda x: x.mean() * 252).rename(name))
    rows.append(dict(strategy="benchmark: BIZD", **E.stats(bizd)))
    res = pd.DataFrame(rows)
    res["commit"] = commit
    res.to_csv(OUT / f"summary_{tag}.csv", index=False)
    pd.concat(by_year, axis=1).T.to_csv(OUT / f"by_year_{tag}.csv")
    pd.concat(by_reg, axis=1).T.to_csv(OUT / f"by_regime_{tag}.csv")
    pd.DataFrame({k: v[0] for k, v in runs.items()}).to_parquet(OUT / f"daily_returns_{tag}.parquet")
    pd.set_option("display.width", 250)
    cols = ["strategy", "ann_return", "ann_vol", "sharpe", "max_drawdown", "hit_rate_monthly",
            "turnover_per_rebalance", "avg_names_long", "alpha_ann", "alpha_t"]
    print(f"{tag} {start}..{end} commit {commit}")
    print(res[[c_ for c_ in cols if c_ in res]].round(3).to_string())
    print(pd.concat(by_reg, axis=1).T.round(3).to_string())

    # figure: cumulative net return of the BIZD-hedged versions and the naive discount
    fig, ax = plt.subplots(figsize=(9, 4.8))
    show = [("benchmark: EW credit BDCs - BIZD", "#7a7a7a"), ("naive_widest_discount | A", "#d9822b"),
            ("fwd_coverage | A", "#2a6fdb"), ("coverage_change_1m | A", "#1b9e77")]
    for name, col in show:
        r = runs[name][0]
        ax.plot(r.index, ((1 + r).cumprod() - 1) * 100, color=col, lw=1.8, label=name.replace(" | A", ", BIZD-hedged"))
    ax.axhline(0, color="#1f1f1f", lw=0.8)
    ax.set_ylabel("cumulative net return, %", fontsize=9)
    ax.set_title(f"Monthly tercile strategies, net of costs, {'holdout 2025-26' if holdout else '2013-2024'}",
                 fontsize=10, loc="left")
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.grid(axis="y", color="#d9d9d9", lw=0.5)
    fig.tight_layout()
    fig.savefig(REPORTS / "figures" / f"m10_backtest_{tag}.png", dpi=150)
    return res


if __name__ == "__main__":
    main(holdout="--holdout" in sys.argv)
