"""Gera os 2 prompts (zero-shot e context-aware) para cada caso do CSV.
Uso: python scripts/build_prompts.py [--csv data/casos_flaky.csv]
Logs de CI (opcional): logs/<id>.txt. Sem log -> 'NOT AVAILABLE' (registre como limitação).
Anti-vazamento: o diff usado é o do último commit anterior ao fix que tocou o arquivo de teste
(NUNCA o diff do commit de correção). Todo código vem do estado commit~1.
"""
import argparse, ast, json, os, re, textwrap
from common import load_cases, clone, sh
from prompts import *


def _funcs(tree):
    return [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]


def _seg(lines, n):
    start = min([d.lineno for d in n.decorator_list] + [n.lineno])
    return textwrap.dedent("\n".join(lines[start - 1:n.end_lineno]))


def touched_functions(repo_dir, commit, path, src):
    """Funções (no estado commit~1) cujas linhas foram alteradas pelo patch de correção."""
    diff = sh(["git", "diff", "-U0", f"{commit}~1", commit, "--", path], cwd=repo_dir, check=False).stdout
    olds = []
    for m in re.finditer(r"^@@ -(\d+)(?:,(\d+))?", diff, re.M):
        a, k = int(m.group(1)), int(m.group(2) or 1)
        olds.append((a, a + max(k, 1) - 1))
    tree = ast.parse(src)
    hits = []
    for a, b in olds:
        cands = [n for n in _funcs(tree) if n.lineno <= b and n.end_lineno >= a]
        if cands:
            inner = max(cands, key=lambda n: n.lineno)  # função mais interna
            if inner not in hits:
                hits.append(inner)
    return hits


def resolve(repo_dir, commit, test):
    """-> (arquivo, src em commit~1, nome da função, código). Aceita 'arq::Classe::teste',
    'arq::...sufixo', 'arq::teste[param]', 'arq::Classe', 'arq (nota)' e 'arq'."""
    path = test.split("::")[0].split(" (")[0].strip()
    src = sh(["git", "show", f"{commit}~1:{path}"], cwd=repo_dir, check=False).stdout
    if not src:  # caminho do CSV pode estar desatualizado: procura pelo nome do arquivo no patch
        base = os.path.basename(path)
        files = sh(["git", "show", "--name-only", "--pretty=format:", commit], cwd=repo_dir).stdout.split()
        for f in files:
            if f.endswith(base):
                path = f
                src = sh(["git", "show", f"{commit}~1:{f}"], cwd=repo_dir, check=False).stdout
                break
    if not src:
        return path, None, None, None
    tree = ast.parse(src)
    lines = src.splitlines()
    name = test.split("::")[-1].split(" (")[0].split("[")[0].strip() if "::" in test else ""
    if name:
        for n in _funcs(tree):
            if n.name == name or (name.startswith("...") and n.name.endswith(name[3:])):
                return path, src, n.name, _seg(lines, n)
    hits = touched_functions(repo_dir, commit, path, src)
    if name:  # nome é de classe (ex.: TestDurations): prioriza funções tocadas dentro dela
        cls = [c for c in ast.walk(tree) if isinstance(c, ast.ClassDef) and c.name == name]
        if cls:
            hits = [h for h in hits if cls[0].lineno <= h.lineno <= cls[0].end_lineno] or hits
    if not hits:
        return path, src, None, None
    return path, src, hits[0].name, "\n\n".join(_seg(lines, h) for h in hits[:3])


def fixtures_of(src):
    tree = ast.parse(src); lines = src.splitlines(); out = []
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and any("fixture" in ast.unparse(d) for d in n.decorator_list):
            start = min(d.lineno for d in n.decorator_list); out.append("\n".join(lines[start - 1:n.end_lineno]))
    return "\n\n".join(out[:5]) or "NOT AVAILABLE"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--csv", default="data/casos_flaky.csv"); a = ap.parse_args()
    os.makedirs("prompts_out", exist_ok=True)
    for _, r in load_cases(a.csv).iterrows():
        try:
            d = clone(r.repo); fpath, src, name, code = resolve(d, r.commit, r.test)
            if not code: print(f"[{r.id}] código não encontrado em {r.commit}~1 ({fpath})"); continue
            prev = sh(["git", "log", "-1", "--format=%H", f"{r.commit}~1", "--", fpath], cwd=d, check=False).stdout.strip()
            diff = sh(["git", "show", "--stat", "-p", "--format=%h %s", prev, "--", fpath], cwd=d, check=False).stdout[:6000] if prev else ""
            logp = f"logs/{r.id}.txt"
            logs = open(logp, encoding="utf8").read()[:6000] if os.path.exists(logp) else "NOT AVAILABLE"
            rec = dict(id=r.id, repo=r.repo, commit=r.commit, test_file=fpath, test_name=name,
                       zero_shot=dict(system=SYSTEM_ZERO, user=ZERO_SHOT.format(test_code=code)),
                       context_aware=dict(system=SYSTEM_CTX, user=CONTEXT_AWARE.format(
                           test_code=code, fixtures=fixtures_of(src), ci_logs=logs, diff_patch=diff or "NOT AVAILABLE")),
                       has_logs=logs != "NOT AVAILABLE")
            json.dump(rec, open(f"prompts_out/{r.id}.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
            print(f"[{r.id}] ok  {fpath}::{name}")
        except Exception as e:
            print(f"[{r.id}] ERRO: {e}")


if __name__ == "__main__":
    main()
