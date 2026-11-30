"""QP2/QP3: consolida results/reexec + classificação do tipo de fix (elimina vs contorna) +
overlap com o patch humano (similaridade textual e de AST via difflib/ast.dump).
  python scripts/qp2_qp3.py --model <MODEL_ID>
Pass@1 e Flip Rate vêm de results/reexec/*.json. Para QP3 (injeção), rode `reexec.py baseline` na versão
corrigida de testes ESTÁVEIS (controle) e conte falhas em data/controles.csv -> ver README."""
import argparse, ast, difflib, glob, json, pandas as pd
from common import load_cases, sh, clone, is_masking

def ast_sim(a,b):
    try: return difflib.SequenceMatcher(None,ast.dump(ast.parse(a)).split(),ast.dump(ast.parse(b)).split()).ratio()
    except Exception: return float("nan")

ap=argparse.ArgumentParser(); ap.add_argument("--model",required=True); a=ap.parse_args()
cases=load_cases().set_index("id",drop=False); rows=[]
for f in sorted(glob.glob(f"results/{a.model}/*_*_0.json")):
    d=json.load(open(f,encoding="utf8")); p=d["parsed"] or {}; c=cases.loc[d["id"]]
    code=p.get("fixed_test_code",""); rec=json.load(open(f"prompts_out/{d['id']}.json",encoding="utf8"))
    orig=rec[d["mode"]]["user"].split("<test_code>\n")[1].split("\n</test_code>")[0]
    human=sh(["git","show","--format=",c.commit,"--",rec["test_file"]],cwd=clone(c.repo),check=False).stdout
    llm_diff="\n".join(difflib.unified_diff(orig.splitlines(),code.splitlines(),lineterm=""))
    rx=f"results/reexec/{d['id']}_{d['mode']}.json"
    try: rx=json.load(open(rx,encoding="utf8"))
    except Exception: rx={}
    try: ast.parse(code); valid=bool(code.strip())
    except Exception: valid=False
    rows.append(dict(id=d["id"],mode=d["mode"],valid_python=valid,
        llm_fix_type_self=p.get("fix_type"),llm_contorna=(p.get("fix_type")=="masks_symptom"),
        human_contorna=(c.get("estrategia")=="contorna"),llm_masks_heur=is_masking(llm_diff),
        human_masks_heur=is_masking(human),
        text_overlap=round(difflib.SequenceMatcher(None,llm_diff,human).ratio(),3),
        ast_overlap=round(ast_sim(orig,code),3),pass_at_1=rx.get("collects_and_runs"),
        flip=rx.get("reproduced_or_fixed"),latency_s=round(d["latency_s"],1)))
df=pd.DataFrame(rows); df.to_csv(f"results/{a.model}/qp2_qp3.csv",index=False)
print(df.groupby("mode").agg(n=("id","count"),valid_python=("valid_python","mean"),llm_contorna=("llm_contorna","mean"),human_contorna=("human_contorna","mean"),
      ast_overlap=("ast_overlap","mean"),pass1=("pass_at_1","mean"),flip=("flip","mean"),
      llm_masks=("llm_masks_heur","mean"),human_masks=("human_masks_heur","mean"),text_overlap=("text_overlap","mean"),lat=("latency_s","mean")).round(3))
