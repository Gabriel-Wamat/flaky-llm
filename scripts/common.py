"""Utilidades compartilhadas. Colunas esperadas em data/casos_flaky.csv
(aliases aceitos em ALIASES):
  id (opcional), repo (owner/name), commit (hash do fix), test (teste), categoria, estrategia
  opcionais: arquivo_teste, data (YYYY-MM-DD), reproduzivel (sim/nao)
"""
import pandas as pd, re, subprocess, os

CATEGORIAS = ["Tempo","Concorrência","Coleção sem ordem","Rede","Dependência de ordem",
              "Vazamento de recurso","Dependência de plataforma","Espera assíncrona",
              "Aleatoriedade","Dependência de ambiente"]

ALIASES = {"repo":["repo","repositorio","repositório","projeto"],
           "commit":["commit","hash","sha","commit_fix"],
           "test":["test","teste","test_name","nome_teste","teste_ou_modulo"],
           "categoria":["categoria","category","causa","categoria_causa"],
           "estrategia":["tipo_estrategia","estrategia","estratégia","strategy","fix_tipo"],
           "arquivo_teste":["arquivo_teste","arquivo","file","test_file"],
           "data":["data","date"]}

REPO_FULL = {"pytest":"pytest-dev/pytest","flask":"pallets/flask","requests":"psf/requests"}

def load_cases(path="data/casos_flaky.csv"):
    df = pd.read_csv(path)
    # 'tipo_estrategia' (corrige causa|contorna) vira 'estrategia'; a descrição livre fica em 'estrategia_desc'
    if "tipo_estrategia" in df.columns and "estrategia" in df.columns:
        df = df.rename(columns={"estrategia":"estrategia_desc"})
    low = {c.lower().strip(): c for c in df.columns}
    ren = {}
    for std, al in ALIASES.items():
        for a in al:
            if a in low: ren[low[a]] = std; break
    df = df.rename(columns=ren)
    if "id" not in df.columns: df.insert(0, "id", [f"c{i+1:02d}" for i in range(len(df))])
    for need in ("repo","commit","test"):
        assert need in df.columns, f"coluna '{need}' ausente no CSV; veja common.py"
    df["repo"] = [REPO_FULL.get(r, r) for r in df.repo]
    # casos agrupados com várias tentativas ("a;b"): 'commits' guarda todas, 'commit' = a primeira
    df["commits"] = df["commit"].astype(str)
    df["commit"] = [c.split(";")[0].strip() for c in df.commits]
    if "estrategia" in df.columns:
        df["estrategia"] = ["corrige" if str(e).startswith("corrige") else "contorna" for e in df.estrategia]
    return df

def sh(cmd, cwd=None, check=True, timeout=None):
    r = subprocess.run(cmd, cwd=cwd, shell=isinstance(cmd,str), capture_output=True, text=True, timeout=timeout)
    if check and r.returncode: raise RuntimeError(f"{cmd}\n{r.stderr}")
    return r

def clone(repo, base=None):
    base = base or os.environ.get("FLAKY_REPOS", "repos")  # no WSL: ~/flaky/repos (disco Linux, mais rápido)
    dest = os.path.join(base, repo.replace("/","__"))
    if not os.path.isdir(dest):
        os.makedirs(base, exist_ok=True)
        sh(["git","clone","--quiet",f"https://github.com/{repo}.git",dest])
    return dest

def is_masking(patch_text):
    """Heurística: o patch só contorna (skip/xfail/afrouxa limite/remove assert)?"""
    added = [l[1:] for l in patch_text.splitlines() if l.startswith("+") and not l.startswith("+++")]
    removed = [l[1:] for l in patch_text.splitlines() if l.startswith("-") and not l.startswith("---")]
    a = "\n".join(added)
    if re.search(r"pytest\.mark\.(skip|skipif|xfail)|pytest\.(skip|xfail)\(|@unittest\.skip", a): return True
    if sum("assert" in l for l in removed) > sum("assert" in l for l in added): return True
    nums_r = [float(x) for l in removed for x in re.findall(r"\d+\.\d+|\d+", l)]
    nums_a = [float(x) for l in added for x in re.findall(r"\d+\.\d+|\d+", l)]
    if nums_r and nums_a and len(removed)==len(added) and max(nums_a)>max(nums_r) \
       and re.search(r"timeout|sleep|wait|<|>|approx|delta", a+"\n".join(removed)): return True
    return False
