"""Weekly forward NII / coverage panel -> data/processed/coverage_weekly.parquet."""
from bdc.features.coverage import build_weekly
from bdc.utils.paths import PROCESSED

o = build_weekly()
o.to_parquet(PROCESSED / "coverage_weekly.parquet", index=False)
print(len(o), "rows;", o.cov_now.notna().mean().round(3), "with current coverage;", o.cov_fwd.notna().mean().round(3), "with forward coverage")
print(o.method.value_counts(dropna=False))
