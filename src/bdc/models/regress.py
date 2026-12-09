"""Panel regression helpers for M7: fixed effects, Driscoll-Kraay / two-way clustered
errors, and a spec log that records every regression run (reports/spec_log.csv)."""
from __future__ import annotations

import csv
import datetime as dt

import numpy as np
import pandas as pd
from linearmodels.panel import PanelOLS

from bdc.utils.paths import REPORTS

SPEC_LOG = REPORTS / "spec_log.csv"
FIELDS = ["date", "milestone", "hypothesis", "spec_id", "dependent", "regressors", "sample", "frequency",
          "se_type", "n_obs", "coef_of_interest", "t_stat", "result", "notes"]


def winsor(s: pd.Series, lo=0.01, hi=0.99) -> pd.Series:
    a, b = s.quantile([lo, hi])
    return s.clip(a, b)


def fit(df: pd.DataFrame, y: str, xs: list[str], entity_fe=True, time_fe=False, se="dk", bandwidth=4):
    d = df.dropna(subset=[y] + xs).set_index(["cik", "week_end"])
    mod = PanelOLS(d[y], d[xs], entity_effects=entity_fe, time_effects=time_fe,
                   drop_absorbed=True, check_rank=False)
    if se == "dk":
        return mod.fit(cov_type="kernel", kernel="bartlett", bandwidth=bandwidth)
    if se == "cluster2":
        return mod.fit(cov_type="clustered", cluster_entity=True, cluster_time=True)
    return mod.fit(cov_type="robust")


def log_spec(res, hypothesis, spec_id, y, xs, sample, se, coef, notes="", milestone="M7"):
    b, t = float(res.params.get(coef, np.nan)), float(res.tstats.get(coef, np.nan))
    p = float(res.pvalues.get(coef, np.nan))
    result = "significant" if p < 0.05 else "not significant"
    row = dict(date=dt.date.today().isoformat(), milestone=milestone, hypothesis=hypothesis, spec_id=spec_id,
               dependent=y, regressors="+".join(xs), sample=sample, frequency="weekly", se_type=se,
               n_obs=int(res.nobs), coef_of_interest=f"{coef}={b:.4f}", t_stat=f"{t:.2f}",
               result=f"{result} (p={p:.3f})", notes=notes)
    new = not SPEC_LOG.exists() or SPEC_LOG.stat().st_size == 0
    with open(SPEC_LOG, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)
    return dict(spec_id=spec_id, hypothesis=hypothesis, y=y, coef=coef, b=b, t=t, p=p, n=int(res.nobs),
                sample=sample, se=se, notes=notes)
