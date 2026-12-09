"""Rate-sensitivity features and the forward NII / forward coverage formulas (M6).

Inputs come from data/processed/rate_sensitivity_rows.csv (one row per shock in
each filing's Item 7A table, annualised, $ per share) and
rate_sensitivity_filings.csv (one row per filing, with floors etc.). Every value
is keyed by the filing's EDGAR filing date, which is when it became public.

Forward NII (handoff doc, "Rate-adjusted forward NII"):

    NII_fwd = NII_run_rate + dNII(r_fwd) - dNII(r_now)

where dNII(r) is the disclosed sensitivity table read at a shock of
(r - r_base) and r_base is the base rate on the table's balance-sheet date.
The table already reflects loan floors and the fixed/floating debt mix, so
reading it at the right shock replaces the single-S formula
S * (max(r_fwd, f) - max(r_now, f)); that simpler version is kept as
`forward_nii_linear` for filings with only one disclosed shock.

The run-rate NII (M2) and the base / current / forward rates (M4) are inputs
here; nothing in this module fetches them.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from bdc.utils.paths import PROCESSED

USABLE_QC_EXCLUDE = ("level_table", "no_table", "no_section", "no_net_column", "unit_unverified")


# ------------------------------------------------------------------ the curve
@dataclass(frozen=True)
class SensCurve:
    """Annual change in NII per share at each rate shock (bp), with (0, 0) added."""
    shocks_bp: np.ndarray
    dnii_ps: np.ndarray

    @classmethod
    def from_rows(cls, shocks_bp, dnii_ps) -> "SensCurve":
        s = pd.Series(np.asarray(dnii_ps, float), index=np.asarray(shocks_bp, float)).dropna()
        s = s[~s.index.duplicated()]
        s.loc[0.0] = 0.0
        s = s.sort_index()
        return cls(s.index.to_numpy(), s.to_numpy())

    @property
    def min_shock(self) -> float:
        return float(self.shocks_bp[0])

    @property
    def max_shock(self) -> float:
        return float(self.shocks_bp[-1])

    def __call__(self, shock_bp: float, extrapolate: str = "flat") -> float:
        """dNII per share at `shock_bp`, linearly interpolated between disclosed shocks.

        Outside the disclosed range: 'flat' holds the end value (conservative when
        floors bind on the downside), 'linear' continues the end segment's slope,
        'nan' returns NaN.
        """
        x, y = self.shocks_bp, self.dnii_ps
        if x[0] <= shock_bp <= x[-1]:
            return float(np.interp(shock_bp, x, y))
        if extrapolate == "nan" or len(x) < 2:
            return float("nan")
        if extrapolate == "flat":
            return float(y[0] if shock_bp < x[0] else y[-1])
        if shock_bp < x[0]:
            slope = (y[1] - y[0]) / (x[1] - x[0])
            return float(y[0] + slope * (shock_bp - x[0]))
        slope = (y[-1] - y[-2]) / (x[-1] - x[-2])
        return float(y[-1] + slope * (shock_bp - x[-1]))

    def s_per_100bp(self, direction: int = -1) -> float:
        """Per-share NII change for a 100 bp move (interpolated), signed as disclosed."""
        return self(100.0 * direction, extrapolate="linear")


# ------------------------------------------------------------------ formulas
def forward_nii(nii_run_rate_ps: float, curve: SensCurve, r_base: float, r_now: float, r_fwd: float,
                extrapolate: str = "flat") -> float:
    """Annual forward NII per share at the market-implied rate path.

    Rates are in percent (e.g. 4.33). r_base is the base rate on the table's
    balance-sheet date, r_now the current rate (the run-rate NII already reflects
    it), r_fwd the market-implied rate 12 months ahead.
    """
    shock_now = (r_now - r_base) * 100.0
    shock_fwd = (r_fwd - r_base) * 100.0
    return nii_run_rate_ps + curve(shock_fwd, extrapolate) - curve(shock_now, extrapolate)


def forward_nii_linear(nii_run_rate_ps: float, s_per_100bp: float, r_now: float, r_fwd: float,
                       floor: float | None = None) -> float:
    """Handoff-doc formula with a single sensitivity S (per-share NII change for +100 bp)
    and an average loan floor f: NII_run + S * (max(r_fwd, f) - max(r_now, f)) / 1%."""
    f = -np.inf if floor is None or floor != floor else floor
    return nii_run_rate_ps + s_per_100bp * (max(r_fwd, f) - max(r_now, f))


def coverage(nii_ps_annual: float, regular_div_ps_annual: float) -> float:
    """NII / regular dividend (both annualised). Below 1.0 = not covered."""
    if not regular_div_ps_annual or regular_div_ps_annual != regular_div_ps_annual:
        return float("nan")
    return nii_ps_annual / regular_div_ps_annual


def nii_rate_beta(s_per_100bp: float, nii_run_rate_ps: float) -> float:
    """Percent change in NII per 100 bp (S / run-rate NII), as a fraction."""
    if not nii_run_rate_ps or nii_run_rate_ps != nii_run_rate_ps:
        return float("nan")
    return s_per_100bp / nii_run_rate_ps


# ------------------------------------------------------------- point in time
def load(rows_path=None, filings_path=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows = pd.read_csv(rows_path or PROCESSED / "rate_sensitivity_rows.csv", parse_dates=["filed", "period_end"])
    fil = pd.read_csv(filings_path or PROCESSED / "rate_sensitivity_filings.csv", parse_dates=["filed", "period_end"])
    return rows, fil


def usable(fil: pd.DataFrame) -> pd.Series:
    qc = fil.qc.fillna("")
    return (fil.n_rows.fillna(0) > 0) & ~qc.str.contains("|".join(USABLE_QC_EXCLUDE))


def curves(rows: pd.DataFrame, fil: pd.DataFrame, col: str = "net_ps") -> dict:
    """accession -> SensCurve, for usable filings only."""
    ok = set(fil.loc[usable(fil), "accession"])
    out = {}
    if col not in rows:
        return out
    for acc, d in rows[rows.accession.isin(ok)].groupby("accession"):
        d = d.dropna(subset=[col])
        if len(d):
            out[acc] = SensCurve.from_rows(d.shock_bp, d[col])
    return out


def asof(fil: pd.DataFrame, ticker: str, date, lag_days: int = 1) -> pd.Series | None:
    """Latest usable filing for `ticker` public by `date`.

    A filing counts from the day after its filing date (lag_days=1): EDGAR filing
    dates have no time of day, and many 10-Qs are filed after the close. Filings
    that only say 'no material change' are skipped, so the prior table carries
    forward, which is what an investor would have used.
    """
    d = pd.Timestamp(date) - pd.Timedelta(days=lag_days)
    f = fil[(fil.ticker == ticker) & (fil.filed <= d) & usable(fil)]
    if f.empty:
        return None
    return f.sort_values(["filed", "accession"]).iloc[-1]


def features(rows: pd.DataFrame, fil: pd.DataFrame) -> pd.DataFrame:
    """One row per usable filing: S at -100 / +100 bp (per share), asymmetry,
    implied floating assets and debt, liability offset, floors."""
    cv = curves(rows, fil)
    cv_inc = curves(rows, fil, "income_ps")
    cv_exp = curves(rows, fil, "expense_ps")
    cv_pct = curves(rows, fil, "pct") if "pct" in rows else {}
    out = []
    for r in fil[usable(fil)].itertuples():
        c = cv.get(r.accession)
        cp = cv_pct.get(r.accession) if getattr(r, "pct_basis", None) == "nii" else None
        if c is None and cp is None:
            continue
        # percent-only tables (NMFC, CION, ...): S per share = beta x run-rate NII, once M2 lands
        up, dn = (c(100, "linear"), c(-100, "linear")) if c is not None else (np.nan, np.nan)
        c = c if c is not None else cp
        inc = cv_inc.get(r.accession)
        exp = cv_exp.get(r.accession)
        inc_up = inc(100, "linear") if inc is not None else np.nan
        exp_up = exp(100, "linear") if exp is not None else np.nan
        sh = r.shares
        out.append(dict(
            ticker=r.ticker, cik=r.cik, accession=r.accession, form=r.form, period_end=r.period_end,
            filed=r.filed, s_up100_ps=up, s_dn100_ps=dn,
            beta_up100_pct=cp(100, "linear") if cp is not None else np.nan,
            beta_dn100_pct=cp(-100, "linear") if cp is not None else np.nan,
            s_up100_extrap=c.max_shock < 100, s_dn100_extrap=c.min_shock > -100,
            # with floors binding, the downside is smaller than the upside
            downside_asymmetry=(-c(-100, "linear") / c(100, "linear")) if c(100, "linear") else np.nan,
            # 100 bp move in floating assets/debt => income/expense change of 1% of their size
            implied_float_assets_usd=inc_up * 100 * sh if sh == sh else np.nan,
            implied_float_debt_usd=exp_up * 100 * sh if sh == sh else np.nan,
            liability_offset=(exp_up / inc_up) if inc_up and inc_up == inc_up else np.nan,
            pct_floating_assets=getattr(r, "pct_floating_assets", np.nan),
            pct_floating_with_floor=getattr(r, "pct_floating_with_floor", np.nan),
            avg_floor_pct=getattr(r, "avg_floor_pct", np.nan),
            pct_fixed_debt_stated=getattr(r, "pct_fixed_debt", np.nan),
            shares=sh, qc=r.qc,
        ))
    df = pd.DataFrame(out)
    if len(df):
        big = df[["s_up100_ps", "s_dn100_ps"]].abs().max(axis=1).fillna(0)
        # > $5/share per 100 bp is a parse error (seen for 2 filings); $1-5 is possible
        # for high-priced shares (PFX) but is usually a unit slip: keep and flag
        df = df[~(big > 5)].copy()
        df["review"] = big.loc[df.index] > 1.0
    return df
