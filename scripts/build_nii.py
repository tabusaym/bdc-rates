import pandas as pd
from bdc.clean.nii import build_nii
from bdc.utils.paths import PROCESSED

u = pd.read_parquet(PROCESSED / "universe.parquet")
nii = build_nii(u.cik.tolist())
nii.to_parquet(PROCESSED / "nii_pit.parquet", index=False)
print(len(nii), nii.nii_source.value_counts().to_dict())
