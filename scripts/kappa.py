"""Segunda classificação independente + kappa de Cohen.
  python scripts/kappa.py make   -> data/anotacao_cega.csv (sem a categoria original; o 2º anotador preenche)
  python scripts/kappa.py score  -> kappa de 'categoria' e 'fix_tipo' (original vs anotador 2)
Colunas a preencher: categoria_a2 (uma das CATEGORIAS) e fix_tipo_a2 (corrige|contorna)."""
import sys, pandas as pd
from sklearn.metrics import cohen_kappa_score
from common import load_cases
if sys.argv[1]=="make":
    df=load_cases(); out=df[["id","repo","commit","test"]].copy(); out["categoria_a2"]=""; out["fix_tipo_a2"]=""
    out.to_csv("data/anotacao_cega.csv",index=False); print("gerado data/anotacao_cega.csv")
else:
    o=load_cases().set_index("id"); a=pd.read_csv("data/anotacao_cega.csv").set_index("id").dropna(subset=["categoria_a2"])
    j=o.join(a[["categoria_a2","fix_tipo_a2"]],how="inner")
    print("n =",len(j),"kappa categoria =",round(cohen_kappa_score(j.categoria,j.categoria_a2),3))
    if "estrategia" in j and j.fix_tipo_a2.notna().any():
        print("kappa fix_tipo =",round(cohen_kappa_score(j.estrategia,j.fix_tipo_a2),3))
    print("Discordâncias:\n",j[j.categoria!=j.categoria_a2][["categoria","categoria_a2"]])
