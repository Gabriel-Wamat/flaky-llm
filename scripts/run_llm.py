"""Executa os prompts na LLM escolhida e salva results/<modelo>/<id>_<modo>_<run>.json
Uso: ANTHROPIC_API_KEY=... python scripts/run_llm.py --provider anthropic --model <MODEL_ID>
     OPENAI_API_KEY=...    python scripts/run_llm.py --provider openai --model <MODEL_ID>
Registra latência (custo temporal) e tokens. temperature=0 por padrão.
"""
import argparse, glob, json, os, time, re
EFFORT="high"
# chave lida de .env na raiz (arquivo ignorado pelo git): ANTHROPIC_API_KEY=sk-ant-...
if os.path.exists(".env"):
    for l in open(".env",encoding="utf8"):
        if "=" in l and not l.lstrip().startswith("#"):
            k,v=l.strip().split("=",1); os.environ.setdefault(k.strip(),v.strip().strip('"'))

def call(provider, model, system, user, temp):
    if provider=="anthropic":
        # Modelos Claude atuais (ex.: claude-opus-5-5) não aceitam temperature (400) e pensam
        # sempre (adaptive thinking): content[0] pode ser um bloco de thinking, não o texto.
        # Profundidade controlada por effort (fixo em todo o experimento -> reprodutível).
        import anthropic; c=anthropic.Anthropic()
        r=c.messages.create(model=model,max_tokens=16000,system=system,
                            output_config={"effort":EFFORT},
                            messages=[{"role":"user","content":user}])
        if r.stop_reason=="refusal": raise RuntimeError(f"recusa: {r.stop_details}")
        txt="".join(b.text for b in r.content if b.type=="text")
        return txt, r.usage.input_tokens, r.usage.output_tokens
    import openai; c=openai.OpenAI()
    r=c.chat.completions.create(model=model,temperature=temp,
        messages=[{"role":"system","content":system},{"role":"user","content":user}])
    return r.choices[0].message.content, r.usage.prompt_tokens, r.usage.completion_tokens

def parse(txt):
    m=re.search(r"\{.*\}",txt,re.S)
    try: return json.loads(m.group(0))
    except Exception: return None

if __name__=="__main__":
    ap=argparse.ArgumentParser(); ap.add_argument("--provider",required=True)
    ap.add_argument("--model",required=True); ap.add_argument("--temp",type=float,default=0.0)  # só usado no provider openai
    ap.add_argument("--effort",default="high")
    ap.add_argument("--runs",type=int,default=1); a=ap.parse_args(); EFFORT=a.effort
    out=f"results/{a.model}"; os.makedirs(out,exist_ok=True)
    for f in sorted(glob.glob("prompts_out/*.json")):
        rec=json.load(open(f))
        for mode in ("zero_shot","context_aware"):
            for k in range(a.runs):
                path=f"{out}/{rec['id']}_{mode}_{k}.json"
                if os.path.exists(path): continue
                t=time.time()
                try: txt,i,o=call(a.provider,a.model,rec[mode]["system"],rec[mode]["user"],a.temp)
                except Exception as e: print(rec["id"],mode,"ERRO",e); continue
                json.dump(dict(id=rec["id"],mode=mode,run=k,latency_s=time.time()-t,tokens_in=i,tokens_out=o,
                               raw=txt,parsed=parse(txt)),open(path,"w"),ensure_ascii=False,indent=1)
                print(rec["id"],mode,f"{time.time()-t:.1f}s")
