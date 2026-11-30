"""QP1: precisão, revocação, F1 por categoria, macro/micro F1, MCC, acurácia; baseline incluído.
Uso: python scripts/metrics_qp1.py --model <MODEL_ID> [--csv data/casos_flaky.csv]
AUC: exige testes estáveis como controle (ver README). Se results tiver 'is_flaky' + controles
com coluna 'is_flaky_real' em data/controles.csv, calcula AUC binária usando 0/1 (sem probabilidade).
"""
import argparse, glob, json, pandas as pd
from sklearn.metrics import precision_recall_fscore_support, matthews_corrcoef, accuracy_score
from common import load_cases, CATEGORIAS
from baseline import predict as baseline_predict

def report(y_true, y_pred, nome):
    labs = sorted(set(y_true)|set(y_pred))
    p,r,f,s = precision_recall_fscore_support(y_true,y_pred,labels=labs,zero_division=0)
    df = pd.DataFrame(dict(categoria=labs,precisao=p,revocacao=r,f1=f,suporte=s))
    micro = precision_recall_fscore_support(y_true,y_pred,average="micro",zero_division=0)[2]
    macro = precision_recall_fscore_support(y_true,y_pred,average="macro",zero_division=0)[2]
    print(f"\n=== {nome} ===\n{df.round(3).to_string(index=False)}")
    print(f"acc={accuracy_score(y_true,y_pred):.3f} microF1={micro:.3f} macroF1={macro:.3f} MCC={matthews_corrcoef(y_true,y_pred):.3f}")
    return df

if __name__=="__main__":
    ap=argparse.ArgumentParser(); ap.add_argument("--model",required=True); ap.add_argument("--csv",default="data/casos_flaky.csv")
    a=ap.parse_args(); cases=load_cases(a.csv).set_index("id")
    for mode in ("zero_shot","context_aware"):
        rows=[]
        for f in glob.glob(f"results/{a.model}/*_{mode}_0.json"):
            d=json.load(open(f)); pr=d["parsed"] or {}
            rows.append((d["id"],cases.loc[d["id"],"categoria"],pr.get("categoria","INVALIDO")))
        if rows:
            ids,yt,yp=zip(*rows); report(yt,yp,f"{a.model} / {mode} (n={len(rows)})")
            pd.DataFrame(rows,columns=["id","real","previsto"]).to_csv(f"results/{a.model}/qp1_{mode}.csv",index=False)
    yt=list(cases.categoria); yp=[baseline_predict(t) for t in cases.test]
    report(yt,yp,"BASELINE (palavras-chave no nome do teste)")
