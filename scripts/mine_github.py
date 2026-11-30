"""Mineração ampliada em PRs/issues (flask, requests, e opcionalmente pytest) via API do GitHub.
  GITHUB_TOKEN=... python scripts/mine_github.py
Saída: data/candidatos_prs.csv (triagem manual obrigatória: muito ruído)."""
import os, time, requests, pandas as pd
TERMS=["flaky","flakey","intermittent","sporadic","non-deterministic","race condition","random failure",
       "timeout","socket","xfail","fails sometimes","unstable test"]
REPOS=["pallets/flask","psf/requests"]
H={"Accept":"application/vnd.github+json"}
if os.getenv("GITHUB_TOKEN"): H["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
rows=[]
for repo in REPOS:
    for t in TERMS:
        for kind in ("pr","issue"):
            q=f'repo:{repo} is:{kind} "{t}" in:title,body'
            r=requests.get("https://api.github.com/search/issues",params={"q":q,"per_page":50},headers=H)
            if r.status_code!=200: print("erro",r.status_code,q); time.sleep(10); continue
            for it in r.json().get("items",[]):
                rows.append(dict(repo=repo,termo=t,tipo=kind,numero=it["number"],titulo=it["title"],
                                 estado=it["state"],criado=it["created_at"][:10],url=it["html_url"]))
            time.sleep(2.5)
df=pd.DataFrame(rows).drop_duplicates(["repo","numero"]); df["confirmado_manual"]=""
df.to_csv("data/candidatos_prs.csv",index=False); print(len(df),"candidatos")
