import pandas as pd
from bdc.clean.dividends import declared_from_releases, match_to_exdates
from bdc.utils.paths import INTERIM, PROCESSED

u = pd.read_parquet(PROCESSED / "universe.parquet")
decl = declared_from_releases(u.cik.tolist())
decl.to_parquet(INTERIM / "edgar" / "dividend_declarations_raw.parquet", index=False)
out = match_to_exdates(decl)
out.to_parquet(PROCESSED / "dividends.parquet", index=False)
c = out[out.in_window]
print(f"{len(decl)} declarations parsed; ex-dates in window {len(c)}, with declared_date {c.declared_date.notna().mean():.1%}")
print(c.declared_kind.value_counts(dropna=False).to_string())
print("declared->ex lag days:", (c.ex_date - c.declared_date).dt.days.describe().round(1).to_dict())
