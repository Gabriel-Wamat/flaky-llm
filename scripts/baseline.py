"""Baseline simples para QP1 (abordagem tradicional): heurística por palavras-chave sobre o
nome do teste. Substitua/estenda com uma ferramenta estática (ex.: regras de iDFlakies/FlakeFlagger)."""
import re
RULES=[("Tempo",r"time|timeout|slow|sleep|delay|clock|duration"),
       ("Rede",r"socket|http|connect|url|network|server|proxy"),
       ("Concorrência",r"thread|lock|race|concurr|parallel|xdist|process"),
       ("Coleção sem ordem",r"order|set|dict|sorted|collect"),
       ("Espera assíncrona",r"async|await|pdb|prompt|eof|wait"),
       ("Aleatoriedade",r"random|seed|uuid"),
       ("Vazamento de recurso",r"leak|close|cleanup|teardown|fd"),
       ("Dependência de plataforma",r"windows|win32|pypy|platform|posix"),
       ("Dependência de ambiente",r"env|path|tmp|home")]
def predict(test_name):
    for cat,rx in RULES:
        if re.search(rx,test_name,re.I): return cat
    return "Tempo"  # classe majoritária (8/27)
