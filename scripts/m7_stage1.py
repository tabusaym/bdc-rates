"""M7 Stage 1: contemporaneous weekly panel regressions (H1, H2).

dd (discount change, dividends added back, x100 = points of NAV) on the weekly
change in a rate-expectation measure (percentage points), market controls and
lagged firm controls, with BDC fixed effects and Driscoll-Kraay errors.
Sample 2012-01 to 2024-12 (the 2025+ holdout is not touched).

H1 predicts a POSITIVE coefficient on the change in expected rates
(expected rates fall = more cuts priced -> discount widens = dd < 0).
H2 predicts a POSITIVE coefficient on dE x sens_dn (BDCs whose NII falls more
when rates are cut react more).
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd
import statsmodels.api as sm

sys.path.insert(0, "src")
from bdc.models import panel  # noqa: E402
from bdc.models.regress import SPEC_LOG, fit, log_spec, winsor  # noqa: E402
from bdc.utils.paths import INTERIM, REPORTS  # noqa: E402

OUT = REPORTS / "m7"
OUT.mkdir(exist_ok=True)

MKT = panel.MARKET_CONTROLS
FIRM = ["disc_lag", "log_adv_lag", "nav_age_lag", "nav_changed_f"]


def reset_log():
    if SPEC_LOG.exists():
        d = pd.read_csv(SPEC_LOG, dtype=str)
        d[d.milestone != "M7"].to_csv(SPEC_LOG, index=False)


def prep() -> pd.DataFrame:
    p = panel.build()
    p["nav_changed_f"] = p.nav_changed.astype(float)
    p["y"] = winsor(p.dd) * 100
    p["y_raw"] = p.dd * 100
    p["y_px"] = winsor(p.dd_px) * 100
    for c in ("sens_dn", "sens_up", "liability_offset"):
        p[c + "_w"] = winsor(p[c])
    # standardise sensitivity over the sample so the interaction reads "per 1 SD"
    for c in ("sens_dn_w", "sens_up_w", "liability_offset_w"):
        p[c + "_z"] = (p[c] - p[c].mean()) / p[c].std()
    p.to_parquet(INTERIM / "m7_panel_weekly.parquet")
    return p


def main():
    reset_log()
    p = prep()
    rows = []

    def run(h, sid, df, y, xs, coef, se="dk", sample="2012-2024 credit BDCs", notes="", **kw):
        r = fit(df, y, xs, se=se, **kw)
        rows.append(log_spec(r, h, sid, y, xs, sample, se, coef, notes))
        return r

    # ---------------- H1: rate measures
    for m in ("dgs2", "implied_12m", "next2_meetings", "dgs10"):
        x = f"dE_{m}"
        run("H1", f"h1_{m}_nocontrols", p, "y", [x], x, notes="no controls")
        run("H1", f"h1_{m}", p, "y", [x] + MKT + FIRM, x)
    sub = p[p.week_end >= "2018-06-01"]
    run("H1", "h1_sr3_12m", sub, "y", ["dE_sr3_12m"] + MKT + FIRM, "dE_sr3_12m", sample="2018-06 to 2024")
    # robustness
    x = "dE_dgs2"
    run("H1", "h1_dgs2_cluster2", p, "y", [x] + MKT + FIRM, x, se="cluster2")
    run("H1", "h1_dgs2_unwinsorized", p, "y_raw", [x] + MKT + FIRM, x)
    run("H1", "h1_dgs2_priceonly", p, "y_px", [x] + MKT + FIRM, x, notes="price-only discount change")
    run("H1", "h1_dgs2_bizd_ctrl", p, "y", [x] + MKT + FIRM + ["bizd_ret"], x,
        sample="2013-02 to 2024", notes="adds BIZD sector return (absorbs common BDC moves)")
    run("H1", "h1_dgs2_liquid", p[p.log_adv_lag >= np.log(1e6)], "y", [x] + MKT + FIRM, x,
        sample="ADV >= $1M", notes="backtest liquidity filter")
    for lab, a, b in (("zlb_2012_15", "2012", "2015-12-15"), ("2016_19", "2015-12-16", "2019-12-31"),
                      ("2020_24", "2020", "2024-12-31"), ("2020_21_covid", "2020", "2021-12-31"),
                      ("2022_24", "2022", "2024-12-31")):
        run("H1", f"h1_dgs2_{lab}", p[(p.week_end >= a) & (p.week_end <= b)], "y", [x] + MKT + FIRM, x, sample=lab)
        run("H1", f"h1_12m_{lab}", p[(p.week_end >= a) & (p.week_end <= b)], "y",
            ["dE_implied_12m"] + MKT + FIRM, "dE_implied_12m", sample=lab)
    for reg in ("hiking", "holding", "cutting"):
        run("H1", f"h1_dgs2_regime_{reg}", p[p.regime == reg], "y", [x] + MKT + FIRM, x, sample=f"regime={reg}")
    # asymmetric: falling vs rising expected rates
    p["dE_dn"] = p.dE_dgs2.clip(upper=0)
    p["dE_up"] = p.dE_dgs2.clip(lower=0)
    r = run("H1", "h1_dgs2_asym_dn", p, "y", ["dE_dn", "dE_up"] + MKT + FIRM, "dE_dn", notes="falling-rate leg")
    rows.append(log_spec(r, "H1", "h1_dgs2_asym_up", "y", ["dE_dn", "dE_up"] + MKT + FIRM,
                         "2012-2024 credit BDCs", "dk", "dE_up", notes="rising-rate leg (same fit)"))

    # aggregate check: equal-weighted average dd, time-series OLS with Newey-West
    agg = p.groupby("week_end")[["y", "dE_dgs2", "dE_implied_12m"] + MKT].mean().dropna()
    for m in ("dE_dgs2", "dE_implied_12m"):
        ts = sm.OLS(agg.y, sm.add_constant(agg[[m] + MKT])).fit(cov_type="HAC", cov_kwds={"maxlags": 4})
        rows.append(dict(spec_id=f"h1_{m}_ew_timeseries", hypothesis="H1", y="ew mean y", coef=m,
                         b=ts.params[m], t=ts.tvalues[m], p=ts.pvalues[m], n=int(ts.nobs),
                         sample="2012-2024", se="newey-west(4)", notes="equal-weighted cross-section"))
        with open(SPEC_LOG, "a") as f:
            f.write(f"{pd.Timestamp.today().date()},M7,H1,h1_{m}_ew_timeseries,ew mean y,{m}+market,2012-2024,"
                    f"weekly,newey-west(4),{int(ts.nobs)},{m}={ts.params[m]:.4f},{ts.tvalues[m]:.2f},"
                    f"p={ts.pvalues[m]:.3f},equal-weighted cross-section\n")

    # ---------------- H2: interaction with rate sensitivity
    for sv in ("sens_dn_w_z", "sens_up_w_z", "liability_offset_w_z"):
        for m in ("dgs2", "implied_12m"):
            x = f"dE_{m}"
            p["ix"] = p[x] * p[sv]
            xs = [x, sv, "ix"] + MKT + FIRM
            run("H2", f"h2_{m}_{sv}", p, "y", xs, "ix", sample="2012-2024, sensitivity known")
            run("H2", f"h2_{m}_{sv}_timefe", p, "y", [sv, "ix"] + FIRM, "ix", time_fe=True,
                sample="2012-2024, sensitivity known", notes="week fixed effects absorb all common shocks")
    p["ix"] = p.dE_dgs2 * p.sens_dn_w_z
    for lab, a, b in (("2016_19", "2015-12-16", "2019-12-31"), ("2020_24", "2020", "2024-12-31"),
                      ("2022_24", "2022", "2024-12-31")):
        run("H2", f"h2_dgs2_sens_dn_timefe_{lab}", p[(p.week_end >= a) & (p.week_end <= b)], "y",
            ["sens_dn_w_z", "ix"] + FIRM, "ix", time_fe=True, sample=lab)

    res = pd.DataFrame(rows)
    res.to_csv(OUT / "stage1_results.csv", index=False)
    pd.set_option("display.width", 200)
    print(res[["spec_id", "b", "t", "p", "n", "sample"]].to_string())


if __name__ == "__main__":
    main()
