from bdc.features.discount import build_daily, to_weekly
from bdc.utils.paths import PROCESSED

d = build_daily()
d.to_parquet(PROCESSED / "discount_daily.parquet", index=False)
w = to_weekly(d)
w.to_parquet(PROCESSED / "discount_weekly.parquet", index=False)
ok = d.discount.notna()
print(f"daily rows {len(d):,}, with discount {ok.mean():.1%}; weekly rows {len(w):,}; companies {d[ok].cik.nunique()}")
print(d[ok].groupby("category").discount.describe().round(3).to_string())
