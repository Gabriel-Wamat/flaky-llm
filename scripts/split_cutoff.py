"""Separa casos anteriores/posteriores à data de corte do modelo (ameaça de contaminação).
  python scripts/split_cutoff.py --cutoff 2025-06-01   (use o cutoff DOCUMENTADO do modelo avaliado)
Requer coluna 'data' no CSV (ou será obtida do git via clone)."""
import argparse, pandas as pd
from common import load_cases, clone, sh
ap=argparse.ArgumentParser(); ap.add_argument("--cutoff",required=True); a=ap.parse_args()
df=load_cases()
if "data" not in df.columns:
    df["data"]=[sh(["git","show","-s","--format=%cs",r.commit],cwd=clone(r.repo)).stdout.strip() for r in df.itertuples()]
df["grupo"]=["pos_cutoff" if d>a.cutoff else "pre_cutoff" for d in df.data]
df.to_csv("data/casos_com_grupo.csv",index=False); print(df.grupo.value_counts())
