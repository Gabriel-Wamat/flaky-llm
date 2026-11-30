"""Harness de reexecução controlada (QP2/QP3).
Para cada caso: checkout commit~1 num worktree, (opcional) aplica o fix da LLM, roda o teste N vezes
com pytest-repeat + xdist + pytest-randomly, SEM e COM sobrecarga de CPU, e reporta falhas.

  # 1) confirmar a instabilidade original (e se é reproduzível)
  python scripts/reexec.py baseline --id c01 --runs 300
  # 2) aplicar o fix de uma LLM e medir flip rate
  python scripts/reexec.py fix --id c01 --model <MODEL_ID> --mode context_aware --runs 300
  # tamanho de amostra para detectar taxa p com confiança 95%
  python scripts/reexec.py n --p 0.0067
Saída: results/reexec/<id>_<label>.json
"""
import argparse, ast, json, math, multiprocessing as mp, os, re, shutil, subprocess, sys, time
from common import load_cases, clone, sh

def runs_needed(p, conf=0.95): return math.ceil(math.log(1-conf)/math.log(1-p))
def detect_prob(p,n): return 1-(1-p)**n

def burn():
    while True: pass

class Load:
    def __init__(self,k): self.k=k; self.ps=[]
    def __enter__(self):
        for _ in range(self.k): p=mp.Process(target=burn,daemon=True); p.start(); self.ps.append(p)
    def __exit__(self,*a):
        for p in self.ps: p.terminate()

def apply_fix(path, test_name, new_code):
    src=open(path).read(); tree=ast.parse(src); lines=src.splitlines()
    for n in ast.walk(tree):
        if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name==test_name:
            start=min([d.lineno for d in n.decorator_list]+[n.lineno]); indent=" "*n.col_offset
            new=[(indent+l if l.strip() else l) for l in new_code.strip("\n").splitlines()]
            lines[start-1:n.end_lineno]=new; open(path,"w").write("\n".join(lines)+"\n"); return True
    return False

def run_tests(wt, test_file, test_name, runs, workers, randomize=True):
    # -k em vez de nodeid: funciona para testes dentro de classes (ex.: TestPDB::test_pdb_and_capsys)
    cmd=[sys.executable,"-m","pytest",test_file,"-k",test_name,f"--count={runs}","-q","-p","no:cacheprovider"]
    if workers>1: cmd+=["-n",str(workers)]
    if not randomize: cmd+=["-p","no:randomly"]
    t=time.time(); r=sh(cmd,cwd=wt,check=False,timeout=3600)
    out=r.stdout+r.stderr
    m=re.search(r"(\d+) failed",out); failed=int(m.group(1)) if m else 0
    m=re.search(r"(\d+) passed",out); passed=int(m.group(1)) if m else 0
    return dict(failed=failed,passed=passed,runs=runs,workers=workers,seconds=round(time.time()-t,1),rc=r.returncode,tail=out[-600:])

def experiment(case, runs, patch_code=None, label="baseline"):
    repo=clone(case.repo); wbase=os.environ.get("FLAKY_WORKTREES","worktrees"); wt=os.path.join(wbase,f"{case.id}_{label}")
    if os.path.isdir(wt): sh(["git","worktree","remove","--force",os.path.abspath(wt)],cwd=repo,check=False)
    os.makedirs(wbase,exist_ok=True)
    sh(["git","worktree","add","--detach",os.path.abspath(wt),f"{case.commit}~1"],cwd=repo)
    if case.repo=="pytest-dev/pytest":   # testa o pytest DO commit~1, não o do PyPI
        sh([sys.executable,"-m","pip","install","-q","--no-deps","-e",os.path.abspath(wt)],timeout=600)
    rec=json.load(open(f"prompts_out/{case.id}.json",encoding="utf8")); tf=rec["test_file"]; name=rec["test_name"]
    res=dict(id=case.id,label=label)
    if patch_code is not None:
        res["patch_applied"]=apply_fix(os.path.join(wt,tf),name,patch_code)
        res["collects_and_runs"]=run_tests(wt,tf,name,1,1)["rc"]==0   # Pass@1
    ncpu=os.cpu_count() or 2
    res["no_load"]=run_tests(wt,tf,name,runs,max(2,ncpu))
    with Load(ncpu*4): res["overload"]=run_tests(wt,tf,name,runs,ncpu*4)
    f=res["no_load"]["failed"]+res["overload"]["failed"]
    res["total_failures"]=f
    res["reproduced_or_fixed"]= (f>0) if patch_code is None else (f==0)
    os.makedirs("results/reexec",exist_ok=True)
    json.dump(res,open(f"results/reexec/{case.id}_{label}.json","w"),indent=1); print(json.dumps(res,indent=1)[:800]); return res

if __name__=="__main__":
    ap=argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("--id"); ap.add_argument("--runs",type=int,default=300)
    ap.add_argument("--model"); ap.add_argument("--mode",default="context_aware"); ap.add_argument("--p",type=float); a=ap.parse_args()
    if a.cmd=="n": print(f"n >= {runs_needed(a.p)} para 95% de detecção; com 50 runs: {detect_prob(a.p,50):.1%}; 300 runs: {detect_prob(a.p,300):.1%}")
    else:
        case=load_cases().set_index("id",drop=False).loc[a.id.upper()]
        if a.cmd=="baseline": experiment(case,a.runs)
        else:
            d=json.load(open(f"results/{a.model}/{a.id}_{a.mode}_0.json",encoding="utf8"))
            code=(d["parsed"] or {}).get("fixed_test_code")
            if not code: print("sem fixed_test_code válido"); raise SystemExit(1)
            experiment(case,a.runs,code,label=f"{a.mode}")
