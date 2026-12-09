"""M9 / H5: does forward coverage predict discount changes and dividend cuts?

Panel: credit BDCs, every 4th Friday 2012-2024 (non-overlapping 1-month steps).
Signals at t (all public before t): forward coverage (rate-adjusted forward NII /
regular dividend), current coverage, rate-implied change (cov_fwd - cov_now),
the 4-week change in forward coverage, and the discount itself.
Targets over h = 4, 13, 26 weeks:
  dd_h   change in discount from t to t+h (points of NAV)
  xr_h   total return minus the equal-weighted credit-BDC return (percent), i.e.
         what a sector-hedged position earns
Only targets that end by 2024-12-31 are used (holdout untouched).

In sample: week fixed effects (pure cross-sectional prediction), Driscoll-Kraay
errors with bandwidth h/4 + 1 months.
Out of sample: expanding window. For each test year 2016-2024, fit on
observations whose target window ended before the year started; score the
year by the mean monthly Spearman rank correlation (IC) between prediction and
outcome, and OOS R2 of within-month demeaned outcomes. Model A = discount only
(the naive "buy the widest discount" signal); model B = discount + coverage.

Cut logit: P(regular-dividend cut with ex-date in (t, t+26w]) on the same
signals; out-of-sample AUC with the same expanding scheme.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score

sys.path.insert(0, "src")
from bdc.models.regress import fit, log_spec, winsor  # noqa: E402
from bdc.utils.paths import PROCESSED, REPORTS  # noqa: E402

OUT = REPORTS / "m9"
OUT.mkdir(exist_ok=True)
HS = (4, 13, 26)
END = pd.Timestamp("2024-12-31")


def build() -> pd.DataFrame:
    w = pd.read_parquet(PROCESSED / "discount_weekly.parquet")
    w = w[w.category != "venture"].sort_values(["cik", "week_end"]).copy()
    cov = pd.read_parquet(PROCESSED / "coverage_weekly.parquet")
    cov["date"] = cov.date.astype("datetime64[us]")
    w = w.merge(cov[["cik", "date", "cov_fwd", "cov_now", "d_cov", "div_annual_ps"]], on=["cik", "date"], how="left")
    g = w.groupby("cik")
    w["log_tr"] = np.log(w.tr_index)
    # sector return: equal-weighted mean weekly TR across credit BDCs
    w["ret_w"] = g.log_tr.diff()
    sec = w.groupby("week_end").ret_w.mean().rename("sec_ret")
    w = w.merge(sec, on="week_end", how="left")
    w["sec_cum"] = w.groupby("cik").sec_ret.cumsum()
    g = w.groupby("cik")
    for h in HS:
        ok = (g.week_end.shift(-h) - w.week_end).dt.days == 7 * h  # no gaps in the window
        w[f"dd_{h}"] = ((g.discount.shift(-h) - w.discount) * 100).where(ok)
        w[f"xr_{h}"] = (((g.log_tr.shift(-h) - w.log_tr) - (g.sec_cum.shift(-h) - w.sec_cum)) * 100).where(ok)
        w[f"end_{h}"] = w.week_end + pd.Timedelta(weeks=h)
    w["dcov_fwd_4w"] = w.cov_fwd - g.cov_fwd.shift(4)
    w["disc"] = w.discount * 100
    w["nav_chg_26w"] = (w.nav_ps_px_basis / g.nav_ps_px_basis.shift(26) - 1) * 100
    w["div_yield"] = w.div_annual_ps / w.close_raw * 100
    # cut target: a cut's ex-date in (t, t + 26 weeks]
    cuts = pd.read_parquet(PROCESSED / "dividend_cuts.parquet")
    cuts = cuts[cuts.status.isin(["ok", "no_announcement_found"])]
    w["cut_26w"] = 0
    for c in cuts.itertuples():
        m = (w.cik == c.cik) & (w.week_end < c.ex_date) & (w.week_end >= c.ex_date - pd.Timedelta(weeks=26))
        w.loc[m, "cut_26w"] = 1
    w["cut_end"] = w.week_end + pd.Timedelta(weeks=26)
    # winsorise signals
    for c in ("cov_fwd", "cov_now", "d_cov", "dcov_fwd_4w", "nav_chg_26w", "div_yield"):
        w[c] = winsor(w[c])
    # monthly sample: every 4th week of the calendar
    wk = (w.week_end - pd.Timestamp("2012-01-06")).dt.days // 7
    w = w[(wk % 4 == 0) & (w.week_end >= "2012-01-01") & (w.week_end <= END)]
    return w.reset_index(drop=True)


SIG_A = ["disc"]
SIG_B = ["disc", "cov_fwd", "d_cov", "dcov_fwd_4w"]
SIG_C = ["disc", "cov_now", "cov_fwd", "d_cov", "dcov_fwd_4w", "nav_chg_26w"]


def in_sample(p):
    rows = []
    for h in HS:
        for y in (f"dd_{h}", f"xr_{h}"):
            d = p[p[f"end_{h}"] <= END].copy()
            d[y] = winsor(d[y])
            for name, xs in (("A_disc", SIG_A), ("B_cov", SIG_B)):
                r = fit(d, y, xs, entity_fe=False, time_fe=True, bandwidth=h // 4 + 1)
                for x in xs:
                    rows.append(dict(y=y, h=h, model=name, x=x, b=r.params[x], t=r.tstats[x], p=r.pvalues[x],
                                     n=int(r.nobs)))
                log_spec(r, "H5", f"m9_{y}_{name}", y, xs, "2012-2024 monthly, week FE", "dk",
                         "cov_fwd" if "cov_fwd" in xs else "disc", milestone="M9")
    return pd.DataFrame(rows)


def oos(p):
    rows = []
    for h in HS:
        for y in (f"dd_{h}", f"xr_{h}"):
            for year in range(2016, 2025):
                start = pd.Timestamp(f"{year}-01-01")
                tr = p[(p[f"end_{h}"] < start)].dropna(subset=[y] + SIG_B)
                te = p[(p.week_end >= start) & (p.week_end < f"{year + 1}-01-01") & (p[f"end_{h}"] <= END)]
                te = te.dropna(subset=[y] + SIG_B)
                if len(te) < 50:
                    continue
                trd = tr.copy()
                trd[y] = winsor(trd[y])
                for name, xs in (("A_disc", SIG_A), ("B_cov", SIG_B)):
                    # cross-sectional model: demean within month in train and test
                    Xtr = trd[xs] - trd.groupby("week_end")[xs].transform("mean")
                    ytr = trd[y] - trd.groupby("week_end")[y].transform("mean")
                    b = np.linalg.lstsq(Xtr.values, ytr.values, rcond=None)[0]
                    Xte = te[xs] - te.groupby("week_end")[xs].transform("mean")
                    yte = te[y] - te.groupby("week_end")[y].transform("mean")
                    pred = Xte.values @ b
                    r2 = 1 - ((yte - pred) ** 2).sum() / (yte ** 2).sum()
                    tmp = te.assign(pred=pred)
                    ics = [spearmanr(g_.pred, g_[y]).statistic for _, g_ in tmp.groupby("week_end") if len(g_) >= 8]
                    rows.append(dict(y=y, h=h, year=year, model=name, oos_r2=r2, ic=np.nanmean(ics),
                                     n=len(te), months=len(ics)))
    return pd.DataFrame(rows)


def cut_logit(p):
    # d_cov = cov_fwd - cov_now, so only two of the three can enter together
    xs_sets = {"A_disc": ["disc"], "B_disc_cov": ["disc", "cov_now", "d_cov"],
               "C_cov_only": ["cov_now", "d_cov"],
               "E_market_nav": ["disc", "nav_chg_26w", "div_yield"],
               "D_full": ["disc", "cov_now", "d_cov", "nav_chg_26w", "div_yield"]}
    d0 = p.dropna(subset=xs_sets["D_full"])
    rows, preds = [], []
    for year in range(2016, 2025):
        start = pd.Timestamp(f"{year}-01-01")
        tr = d0[d0.cut_end < start]
        te = d0[(d0.week_end >= start) & (d0.week_end < f"{year + 1}-01-01") & (d0.cut_end <= END + pd.Timedelta(weeks=26))]
        if te.cut_26w.sum() < 2 or len(te) < 50:
            continue
        for name, xs in xs_sets.items():
            m = sm.Logit(tr.cut_26w, sm.add_constant(tr[xs])).fit(disp=0)
            pr = m.predict(sm.add_constant(te[xs], has_constant="add"))
            preds.append(pd.DataFrame(dict(model=name, year=year, y=te.cut_26w.values, p=pr.values)))
            rows.append(dict(year=year, model=name, auc=roc_auc_score(te.cut_26w, pr), n=len(te),
                             cuts=int(te.cut_26w.sum())))
    pr = pd.concat(preds)
    pooled = pr.groupby("model").apply(lambda g: pd.Series(dict(auc_pooled=roc_auc_score(g.y, g.p), n=len(g),
                                                                 positives=int(g.y.sum()))))
    full = sm.Logit(d0[d0.cut_end <= END].cut_26w,
                    sm.add_constant(d0[d0.cut_end <= END][xs_sets["D_full"]])).fit(disp=0, cov_type="cluster",
                                                                                  cov_kwds={"groups": d0[d0.cut_end <= END].cik})
    yr = pd.DataFrame(rows)
    pooled["auc_mean_of_years"] = yr.groupby("model").auc.mean()
    pooled["years_above_0_5"] = yr.groupby("model").auc.apply(lambda a: int((a > 0.5).sum()))
    return yr, pooled, full


def main():
    p = build()
    p.to_parquet(PROCESSED.parent / "interim" / "m9_panel_monthly.parquet")
    print("rows", len(p), "with cov_fwd", p.cov_fwd.notna().sum(), "cut months", p.cut_26w.sum())
    ins = in_sample(p)
    ins.to_csv(OUT / "predictive_in_sample.csv", index=False)
    o = oos(p)
    o.to_csv(OUT / "predictive_oos_by_year.csv", index=False)
    osum = o.groupby(["y", "model"]).agg(ic_mean=("ic", "mean"), ic_t=("ic", lambda s: s.mean() / s.std() * np.sqrt(len(s))),
                                         oos_r2_mean=("oos_r2", "mean"), years=("year", "count")).reset_index()
    osum.to_csv(OUT / "predictive_oos_summary.csv", index=False)
    lg, pooled, full = cut_logit(p)
    lg.to_csv(OUT / "cut_logit_oos_by_year.csv", index=False)
    pooled.to_csv(OUT / "cut_logit_oos_pooled.csv")
    with open(OUT / "cut_logit_full_sample.txt", "w") as f:
        f.write(full.summary().as_text())
    with open(REPORTS / "spec_log.csv", "a") as f:
        for r in osum.itertuples():
            f.write(f"{pd.Timestamp.today().date()},M9,H5,oos_{r.y}_{r.model},{r.y},{r.model},2016-2024 OOS expanding,"
                    f"monthly,IC t across years,,ic={r.ic_mean:.3f},{r.ic_t:.2f},oos_r2={r.oos_r2_mean:.3f},\n")
        for m, r in pooled.iterrows():
            f.write(f"{pd.Timestamp.today().date()},M9,H5,cut_logit_{m},cut in 26w,{m},2016-2024 OOS expanding,"
                    f"monthly,AUC,{int(r.n)},auc={r.auc_pooled:.3f},,,\n")
    pd.set_option("display.width", 220)
    print(ins[ins.x.isin(["cov_fwd", "d_cov", "dcov_fwd_4w", "disc"])].round(3).to_string())
    print(osum.round(3).to_string())
    print(lg.pivot_table(index="year", columns="model", values="auc").round(3))
    print(pooled.round(3))
    print(full.summary())


if __name__ == "__main__":
    main()
