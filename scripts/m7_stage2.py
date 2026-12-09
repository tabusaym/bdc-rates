"""M7 Stage 2: timing and lags (H3).

1. Local projections (Jorda): for h = 0..12 weeks, the cumulative discount change
   from t to t+h (sum of weekly dd, x100) on the shock at t, with BDC fixed
   effects, market controls at t, four lags of the shock and of dd, lagged firm
   controls, and Driscoll-Kraay errors (bandwidth h+1).
   Shocks: weekly change in the 12M implied rate, in the 2Y yield, and (for
   comparison) the HY bond return (credit news).
2. The same projection for the rate measure itself (time series, Newey-West),
   so a growing discount response can be told apart from rates that keep moving.
3. Distributed lags: dd_t on the shock at t..t-8 plus controls; joint Wald test
   that the lags 1-8 are zero.
Sample 2012-01 to 2024-12 (holdout untouched).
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
from bdc.models import panel  # noqa: E402
from bdc.models.regress import fit, log_spec  # noqa: E402
from bdc.utils.paths import INTERIM, REPORTS  # noqa: E402

OUT = REPORTS / "m7"
FIG = REPORTS / "figures"
H = 12
MKT = panel.MARKET_CONTROLS
FIRM = ["disc_lag", "log_adv_lag", "nav_age_lag", "nav_changed_f"]


def add_leads_lags(p: pd.DataFrame, shocks: list[str]) -> pd.DataFrame:
    p = p.sort_values(["cik", "week_end"]).copy()
    g = p.groupby("cik")
    # consecutive-week guard: a row's dd is NaN when the gap to the previous week is not 7 days
    cum = p.y.copy()
    p["cy_0"] = cum
    for h in range(1, H + 1):
        cum = cum + g.y.shift(-h)
        p[f"cy_{h}"] = cum
    for k in range(1, 9):
        p[f"y_l{k}"] = g.y.shift(k)
        for s in shocks:
            p[f"{s}_l{k}"] = g[s].shift(k)
    return p


def lp(p, shock, dep="cy", controls_extra=()):
    rows = []
    lags = [f"{shock}_l{k}" for k in range(1, 5)] + [f"y_l{k}" for k in range(1, 5)]
    ctrl = [c for c in MKT if c != shock] + list(controls_extra)
    for h in range(H + 1):
        xs = [shock] + ctrl + lags + FIRM
        r = fit(p, f"{dep}_{h}", xs, bandwidth=h + 1)
        rows.append(dict(shock=shock, h=h, b=r.params[shock], se=r.std_errors[shock], t=r.tstats[shock],
                         p=r.pvalues[shock], n=int(r.nobs)))
    return pd.DataFrame(rows)


def rate_path(shock_col: str) -> pd.DataFrame:
    """Cumulative change in the shock variable itself from t to t+h, on its value at t."""
    r = panel.weekly_rates().merge(panel.weekly_controls(), on="week_end", how="left")
    r = r[(r.week_end >= "2012-01-01") & (r.week_end <= "2024-12-31")].set_index("week_end")
    s = r[shock_col]
    rows = []
    for h in range(H + 1):
        y = sum(s.shift(-k) for k in range(h + 1))
        X = pd.concat([s.rename("shock")] + [s.shift(k).rename(f"l{k}") for k in range(1, 5)], axis=1)
        d = pd.concat([y.rename("y"), X], axis=1).dropna()
        m = sm.OLS(d.y, sm.add_constant(d.drop(columns="y"))).fit(cov_type="HAC", cov_kwds={"maxlags": h + 1})
        rows.append(dict(shock=shock_col, h=h, b=m.params["shock"], se=m.bse["shock"]))
    return pd.DataFrame(rows)


def main():
    p = pd.read_parquet(INTERIM / "m7_panel_weekly.parquet")
    shocks = ["dE_implied_12m", "dE_dgs2", "hyg_ret"]
    p = add_leads_lags(p, shocks)
    # px-only cumulative (no NAV arrivals inside the window)
    g = p.groupby("cik")
    cum = p.y_px.copy()
    p["cpx_0"] = cum
    for h in range(1, H + 1):
        cum = cum + g.y_px.shift(-h)
        p[f"cpx_{h}"] = cum

    res = []
    for s in shocks:
        extra = ("dE_implied_12m",) if s == "hyg_ret" else ()
        d = lp(p, s, controls_extra=extra)
        d["dep"] = "discount"
        res.append(d)
    d = lp(p, "dE_implied_12m", dep="cpx")
    d["dep"] = "discount_price_only"
    res.append(d)
    lpres = pd.concat(res)
    lpres.to_csv(OUT / "stage2_local_projections.csv", index=False)

    paths = pd.concat([rate_path("dE_implied_12m"), rate_path("dE_dgs2"), rate_path("hyg_ret")])
    paths.to_csv(OUT / "stage2_shock_paths.csv", index=False)

    # log the h=0 / h=4 / h=12 coefficients and the change from h=0 to h=12
    from bdc.models.regress import SPEC_LOG
    with open(SPEC_LOG, "a") as f:
        for r in lpres.itertuples():
            if r.h in (0, 4, 8, 12):
                f.write(f"{pd.Timestamp.today().date()},M7,H3,lp_{r.dep}_{r.shock}_h{r.h},cum dd t..t+{r.h},"
                        f"{r.shock}+market+4 lags+firm,2012-2024,weekly,driscoll-kraay({r.h + 1}),{r.n},"
                        f"{r.shock}={r.b:.4f},{r.t:.2f},p={r.p:.3f},local projection\n")

    # ---------------- distributed lags
    dl_rows = []
    for s in ("dE_implied_12m", "dE_dgs2"):
        lags = [f"{s}_l{k}" for k in range(1, 9)]
        xs = [s] + lags + MKT + FIRM
        r = fit(p, "y", xs)
        # joint test that lags 1-8 are all zero
        R = np.zeros((8, len(r.params)))
        names = list(r.params.index)
        for i, l in enumerate(lags):
            R[i, names.index(l)] = 1
        w = r.wald_test(R, np.zeros(8))
        sum_lags = r.params[lags].sum()
        v = r.cov.loc[lags, lags].values.sum()
        dl_rows.append(dict(shock=s, b0=r.params[s], t0=r.tstats[s],
                            **{f"b_l{k}": r.params[f"{s}_l{k}"] for k in range(1, 9)},
                            **{f"t_l{k}": r.tstats[f"{s}_l{k}"] for k in range(1, 9)},
                            sum_lags=sum_lags, t_sum_lags=sum_lags / np.sqrt(v),
                            wald_stat=float(w.stat), wald_p=float(w.pval), n=int(r.nobs)))
        log_spec(r, "H3", f"dl8_{s}_contemporaneous", "y", xs, "2012-2024 credit BDCs", "dk", s)
        with open(SPEC_LOG, "a") as f:
            f.write(f"{pd.Timestamp.today().date()},M7,H3,dl8_{s}_lags_joint,y,{s} lags 1-8,2012-2024,weekly,"
                    f"driscoll-kraay(4),{int(r.nobs)},sum_lags={sum_lags:.4f},{sum_lags / np.sqrt(v):.2f},"
                    f"wald p={float(w.pval):.3f},joint test lags 1-8 = 0\n")
    dl = pd.DataFrame(dl_rows)
    dl.to_csv(OUT / "stage2_distributed_lags.csv", index=False)

    pd.set_option("display.width", 220)
    print(lpres.pivot_table(index="h", columns=["dep", "shock"], values=["b", "t"]).round(2).to_string())
    print(paths.pivot_table(index="h", columns="shock", values="b").round(3).to_string())
    print(dl.T.to_string())
    plot(lpres, paths)


def plot(lpres, paths):
    ink, grid, c1 = "#1f1f1f", "#d9d9d9", "#2a6fdb"
    panels = [
        ("dE_implied_12m", "discount", "Discount response to a +1 pt move\nin the 12M implied policy rate", "points of NAV"),
        ("dE_dgs2", "discount", "Discount response to a +1 pt move\nin the 2Y Treasury yield", "points of NAV"),
        ("hyg_ret", "discount", "Discount response to a +1% weekly\nHY bond (HYG) return", "points of NAV"),
    ]
    fig, axes = plt.subplots(2, 3, figsize=(13, 7.2), sharex=True)
    for ax, (s, dep, title, unit) in zip(axes[0], panels):
        d = lpres[(lpres.shock == s) & (lpres.dep == dep)].sort_values("h")
        scale = 0.01 if s == "hyg_ret" else 1.0  # hyg_ret is a fraction: show per 1% return
        b, se = d.b * scale, d.se * scale
        ax.fill_between(d.h, b - 1.96 * se, b + 1.96 * se, color=c1, alpha=0.15, linewidth=0)
        ax.plot(d.h, b, color=c1, lw=2, marker="o", ms=4)
        ax.axhline(0, color=ink, lw=0.8)
        ax.set_title(title, fontsize=10, color=ink, loc="left")
        ax.set_ylabel(unit, fontsize=9)
    for ax, (s, _, _, _) in zip(axes[1], panels):
        d = paths[paths.shock == s].sort_values("h")
        ax.fill_between(d.h, d.b - 1.96 * d.se, d.b + 1.96 * d.se, color="#7a7a7a", alpha=0.15, linewidth=0)
        ax.plot(d.h, d.b, color="#4d4d4d", lw=2, marker="o", ms=4)
        ax.axhline(0, color=ink, lw=0.8)
        ax.axhline(1, color=grid, lw=0.8, ls="--")
        ax.set_title("...and how the shock itself carries on\n(cumulative change per unit shock)", fontsize=10,
                     color=ink, loc="left")
        ax.set_xlabel("weeks after the shock", fontsize=9)
    for ax in axes.flat:
        ax.grid(axis="y", color=grid, lw=0.5)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.tick_params(labelsize=8)
    fig.suptitle("Local projections, credit BDCs 2012-2024, weekly; shaded = 95% band (Driscoll-Kraay)",
                 fontsize=11, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(FIG / "m7_local_projections.png", dpi=150)


if __name__ == "__main__":
    main()
