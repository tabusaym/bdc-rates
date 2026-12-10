"""M12 tests (spec fixed in reports/m12_preregistration.md).

Everything here takes a sample window, so the same code runs on the development samples
and, once, on the fresh samples.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

from bdc.clean.prices import parse_chart
from bdc.ingest import prices as yahoo
from bdc.utils.paths import PROCESSED

BDC_COST = dict(trade=20.0, etf=6.0, borrow=100.0)   # bp per dollar traded; bp/yr on shorts
CEF_COST = dict(trade=25.0, etf=6.0, borrow=100.0)


# ---------------------------------------------------------------- data
def etf_returns() -> pd.DataFrame:
    out = {}
    for t in ("HYG", "SPY", "BIZD"):
        yahoo.pull(t, start="2005-01-01", pull_date="m12")
        d, _ = parse_chart(yahoo.YAHOO_DIR / t / "m12.json")
        out[t] = d.set_index("date").ret_tr
    return pd.DataFrame(out)


def bdc_panel(kind: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Daily total returns and 60d median dollar volume, wide (date x cik). kind: main|backcast."""
    if kind == "backcast":
        d = pd.read_parquet(PROCESSED / "backcast_daily.parquet")
    else:
        d = pd.read_parquet(PROCESSED / "discount_daily.parquet", columns=["cik", "date", "ret_tr", "category", "dollar_volume"])
        d = d[d.category != "venture"].sort_values(["cik", "date"])
        d["adv_60d"] = d.groupby("cik").dollar_volume.transform(lambda s: s.rolling(60, min_periods=40).median())
    d["date"] = pd.to_datetime(d.date)
    R = d.pivot_table(index="date", columns="cik", values="ret_tr")
    R = R.where(R.abs() < 0.75)
    A = d.pivot_table(index="date", columns="cik", values="adv_60d").reindex(R.index)
    return R, A


def cef_panel() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    d = pd.read_parquet(PROCESSED / "cef_daily.parquet")
    d["date"] = pd.to_datetime(d.date)
    R = d.pivot_table(index="date", columns="ticker", values="ret_tr")
    A = d.pivot_table(index="date", columns="ticker", values="adv_60d").reindex(R.index)
    D = d.pivot_table(index="date", columns="ticker", values="discount").reindex(R.index)
    return R, A, D


def eligible(A: pd.DataFrame, min_adv: float) -> pd.DataFrame:
    """Eligibility known at the previous close."""
    return (A.shift(1) >= min_adv)


def ew_return(R: pd.DataFrame, E: pd.DataFrame) -> pd.Series:
    return R.where(E).mean(axis=1)


# ---------------------------------------------------------------- stats
def nw_mean(x: pd.Series, lags: int) -> tuple[float, float, float, int]:
    x = x.dropna()
    m = sm.OLS(x.values, np.ones(len(x))).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return float(m.params[0]), float(m.tvalues[0]), float(m.pvalues[0]), len(x)


def nw_slope(y: pd.Series, x: pd.Series, lags: int):
    df = pd.concat([y.rename("y"), x.rename("x")], axis=1).dropna()
    m = sm.OLS(df.y, sm.add_constant(df.x)).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return float(m.params["x"]), float(m.tvalues["x"]), float(m.pvalues["x"]), len(df)


def perf(r: pd.Series, per_year: int) -> dict:
    r = r.dropna()
    if len(r) < 3:
        return dict(ann_ret=np.nan, ann_vol=np.nan, sharpe=np.nan, max_dd=np.nan)
    ann = (1 + r).prod() ** (per_year / len(r)) - 1
    vol = r.std() * np.sqrt(per_year)
    idx = (1 + r).cumprod()
    return dict(ann_ret=ann, ann_vol=vol, sharpe=r.mean() * per_year / vol if vol else np.nan,
                max_dd=float((idx / idx.cummax() - 1).min()))


# ---------------------------------------------------------------- B1 / C2: credit under-reaction
def weekly(r: pd.Series) -> pd.Series:
    return (1 + r.fillna(0)).resample("W-FRI").prod() - 1


def credit_underreaction(sector_daily: pd.Series, etf: pd.DataFrame, start, end, cost: dict):
    """Returns (stats dict, weekly strategy net return series)."""
    W = pd.DataFrame({"R": weekly(sector_daily), "HYG": weekly(etf.HYG), "SPY": weekly(etf.SPY)}).dropna()
    W = W[(W.R != 0)]
    n = len(W)
    bH = np.full(n, np.nan)
    bS = np.full(n, np.nan)
    for i in range(n):
        lo = max(0, i - 103)
        if i + 1 - lo < 26:
            continue
        w = W.iloc[lo:i + 1]
        X = sm.add_constant(w[["HYG", "SPY"]])
        b = np.linalg.lstsq(X.values, w.R.values, rcond=None)[0]
        bH[i], bS[i] = b[1], b[2]
    W["bH"], W["bS"] = bH, bS
    W["S"] = (1 + W.HYG).rolling(12).apply(np.prod, raw=True) - 1
    # hedged return in week w+k using betas fixed at week w
    h_next = {}
    for k in range(1, 5):
        h_next[k] = W.R.shift(-k) - W.bH * W.HYG.shift(-k) - W.bS * W.SPY.shift(-k)
    W["Y"] = sum(h_next.values())
    W["h1"] = h_next[1]
    s = W[(W.index >= start) & (W.index <= end)].dropna(subset=["S", "bH"])
    coef, t, p, nobs = nw_slope(s.Y, s.S, lags=6)
    # strategy: hold sign(S_t) units of the hedged sector in week t+1
    pos = np.sign(s.S)
    gross = pos * s.h1
    turn = pos.diff().abs().fillna(1.0)
    tc = turn * (cost["trade"] + cost["etf"] * (s.bH.abs() + s.bS.abs())) / 1e4
    short_dollars = np.where(pos > 0, s.bH.clip(lower=0) + s.bS.clip(lower=0), 1.0)
    borrow = short_dollars * cost["borrow"] / 1e4 / 52
    net = (gross - tc - borrow).dropna()
    net2 = (gross - 2 * tc - 2 * borrow).dropna()
    st = dict(coef=coef, t=t, p=p, n=nobs, mean_beta_hyg=float(s.bH.mean()), mean_beta_spy=float(s.bS.mean()),
              share_long=float((pos > 0).mean()), gross_ann=float(gross.mean() * 52),
              **{f"net_{k}": v for k, v in perf(net, 52).items()},
              net2x_ann_ret=perf(net2, 52)["ann_ret"])
    return st, net


# ---------------------------------------------------------------- monthly long-vs-EW backtest
def month_ends(idx: pd.DatetimeIndex, start, end) -> list:
    s = pd.Series(idx, index=idx)
    me = s.groupby([idx.year, idx.month]).max()
    return [d for d in me if pd.Timestamp(start) <= d <= pd.Timestamp(end)]


def long_vs_ew(R: pd.DataFrame, E: pd.DataFrame, pick, start, end, cost: dict, hedge: pd.Series | None = None):
    """pick(s, eligible_ids) -> list of ids to hold long (equal weight). Short = EW of eligible.

    Trades at the close of s+1, holds buy-and-hold to the next execution day.
    Returns monthly DataFrame: gross, net, net2x, n_long, n_univ.
    """
    dates = R.index
    sigs = month_ends(dates, start, end)
    rows = []
    prev_wl, prev_ws = pd.Series(dtype=float), pd.Series(dtype=float)
    for i, s in enumerate(sigs[:-1]):
        pos = dates.searchsorted(s)
        if pos + 1 >= len(dates):
            break
        e0 = dates[pos + 1]
        nxt = dates.searchsorted(sigs[i + 1])
        if nxt + 1 >= len(dates):
            break
        e1 = dates[nxt + 1]
        univ = [c for c in E.columns if E.at[s, c] and pd.notna(R.at[s, c])]
        longs = [c for c in pick(s, univ) if c in univ]
        if len(univ) < 5:
            continue
        seg = R.loc[(R.index > e0) & (R.index <= e1)]

        def leg(ids):
            if not ids:
                return 0.0, pd.Series(dtype=float)
            g = (1 + seg[ids].fillna(0)).prod()
            w = pd.Series(1.0 / len(ids), index=ids)
            return float((w * g).sum() - 1), w * g / (w * g).sum()

        rl, end_wl = leg(longs)
        rs, end_ws = leg(univ)
        if hedge is not None:  # secondary: short an ETF instead of the EW basket
            rs = float((1 + hedge.reindex(seg.index).fillna(0)).prod() - 1)
        wl = pd.Series(1.0 / len(longs), index=longs) if longs else pd.Series(dtype=float)
        ws = pd.Series(1.0 / len(univ), index=univ)
        tl = wl.subtract(prev_wl, fill_value=0).abs().sum() if longs else prev_wl.abs().sum()
        ts = ws.subtract(prev_ws, fill_value=0).abs().sum() if longs else prev_ws.abs().sum()
        days = len(seg)
        if hedge is not None:
            ts = abs(len(longs) > 0) - abs(len(prev_wl) > 0)  # ETF hedge opened/closed
            ts = abs(ts) * cost["etf"] / cost["trade"]
        if longs:
            gross = rl - rs
            tc = (tl + ts) * cost["trade"] / 1e4
            borrow = cost["borrow"] / 1e4 * days / 252
        else:
            gross, borrow = 0.0, 0.0
            tc = (tl + ts) * cost["trade"] / 1e4
        rows.append(dict(signal=s, exec=e0, gross=gross, net=gross - tc - borrow, net2x=gross - 2 * (tc + borrow),
                         n_long=len(longs), n_univ=len(univ), long_ret=rl, ew_ret=rs))
        prev_wl, prev_ws = (end_wl, end_ws) if longs else (pd.Series(dtype=float), pd.Series(dtype=float))
    return pd.DataFrame(rows)


def summarize_monthly(m: pd.DataFrame) -> dict:
    act = m[m.n_long > 0]
    mean, t, p, n = nw_mean(act.gross, lags=3)
    return dict(coef=mean, t=t, p=p, n=n, months_total=len(m), avg_n_long=float(act.n_long.mean()),
                avg_n_univ=float(m.n_univ.mean()), gross_ann=float(act.gross.mean() * 12),
                **{f"net_{k}": v for k, v in perf(m.net, 12).items()}, net2x_ann_ret=perf(m.net2x, 12)["ann_ret"])


# ---------------------------------------------------------------- B4 / C1: discount z-score
def zscore_weekly(D_weekly: pd.DataFrame) -> pd.DataFrame:
    mu = D_weekly.rolling(52, min_periods=40).mean()
    sd = D_weekly.rolling(52, min_periods=40).std()
    return (D_weekly - mu) / sd


def bottom_tercile_picker(Z: pd.DataFrame):
    def pick(s, univ):
        z = Z.loc[:s].iloc[-1] if len(Z.loc[:s]) else pd.Series(dtype=float)
        z = z.reindex(univ).dropna()
        if len(z) < 6:
            return []
        k = len(z) // 3
        return z.nsmallest(k).index.tolist()
    return pick


# ---------------------------------------------------------------- B2: NAV-release drift
def nav_events(R: pd.DataFrame, E: pd.DataFrame, start, end) -> pd.DataFrame:
    n = pd.read_parquet(PROCESSED / "nav_pit.parquet")
    u = pd.read_parquet(PROCESSED / "universe.parquet")
    n = n[n.cik.isin(u[u.category == "credit"].cik) & n.nav_ok].sort_values(["cik", "period_end"])
    n["prev_nav"] = n.groupby("cik").nav_ps_today_basis.shift(1)
    n["prev_pe"] = n.groupby("cik").period_end.shift(1)
    gap = (n.period_end - n.prev_pe).dt.days
    n = n[gap.between(60, 120)].copy()
    n["lchg"] = np.log(n.nav_ps_today_basis / n.prev_nav)
    n["known_date"] = pd.to_datetime(n.known_date)
    n = n[(n.known_date >= start) & (n.known_date <= end)]
    n["q"] = n.known_date.dt.to_period("Q").astype(str)
    n["surprise"] = n.lchg - n.groupby("q").lchg.transform("median")
    lo, hi = n.surprise.quantile([0.01, 0.99])
    n["surprise"] = n.surprise.clip(lo, hi)
    ew = ew_return(R, E)
    dates = R.index
    car, car01 = [], []
    for r in n.itertuples():
        if r.cik not in R.columns:
            car.append(np.nan); car01.append(np.nan); continue
        p0 = dates.searchsorted(r.known_date)  # index of day 0 (or next trading day)
        if p0 + 61 >= len(dates):
            car.append(np.nan); car01.append(np.nan); continue
        win = slice(p0 + 2, p0 + 62)  # returns earned from close of +1 to close of +61
        ri, rm = R[r.cik].iloc[win], ew.iloc[win]
        car.append(float((1 + ri.fillna(0)).prod() - (1 + rm.fillna(0)).prod()) if ri.notna().sum() > 40 else np.nan)
        w01 = slice(p0, p0 + 2)
        car01.append(float((1 + R[r.cik].iloc[w01].fillna(0)).prod() - (1 + ew.iloc[w01].fillna(0)).prod()))
    n["car_2_61"], n["car_0_1"] = car, car01
    n["month"] = n.known_date.dt.to_period("M").astype(str)
    return n


def nav_drift_test(ev: pd.DataFrame) -> dict:
    e = ev.dropna(subset=["car_2_61", "surprise"])
    m = smf.ols("car_2_61 ~ surprise + C(q)", data=e).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(e.month)[0]})
    m01 = smf.ols("car_0_1 ~ surprise + C(q)", data=e.dropna(subset=["car_0_1"])).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(e.dropna(subset=["car_0_1"]).month)[0]})
    return dict(coef=float(m.params["surprise"]), t=float(m.tvalues["surprise"]), p=float(m.pvalues["surprise"]), n=int(m.nobs),
                announce_coef=float(m01.params["surprise"]), announce_t=float(m01.tvalues["surprise"]),
                surprise_sd=float(e.surprise.std()))


def nav_drift_picker(ev: pd.DataFrame):
    def pick(s, univ):
        w = ev[(ev.known_date < s) & (ev.known_date >= s - pd.Timedelta(days=60)) & ev.cik.isin(univ)]
        w = w.sort_values("known_date").drop_duplicates("cik", keep="last")
        if len(w) < 6:
            return []
        return w.nlargest(len(w) // 3, "surprise").cik.tolist()
    return pick


# ---------------------------------------------------------------- B3: insider purchases
def insider_picker():
    d = pd.read_parquet(PROCESSED / "insider_tx.parquet")
    p = d[(d.code == "P") & (d.is_director | d.is_officer) & (d.value >= 10_000) & (d.form == "4")]
    p = p[["cik", "filed"]].drop_duplicates()

    def pick(s, univ):
        w = p[(p.filed <= s) & (p.filed > s - pd.Timedelta(days=30))]
        return sorted(set(w.cik) & set(univ))
    return pick, p
