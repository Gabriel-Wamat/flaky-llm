# Detecção e Mitigação de Testes Flaky com LLMs

## Setup
```
python -m venv .venv && .venv/Scripts/activate      # Windows (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
echo ANTHROPIC_API_KEY=sk-ant-... > .env            # .env está no .gitignore: nunca commitar a chave
```
- `data/casos_flaky.csv` já está no repositório (27 casos; colunas mapeadas em `scripts/common.py`).
- Rode sempre a partir da raiz do projeto. No Windows, defina `PYTHONUTF8=1`.
- Modelo avaliado: **Claude Opus 5.5** (`claude-opus-5-5`), effort `medium`, trava de gasto `--budget 4.5`. Esse modelo não aceita
  `temperature`: o determinismo é controlado fixando modelo, effort e prompts (declarar no artigo).

## Pipeline (ordem de execução)
| Passo | Comando | Saída |
|---|---|---|
| 1. Prompts (54 = 27 x 2) | `python scripts/build_prompts.py` | `prompts_out/<id>.json` |
| 2. (opcional) logs de CI | salvar em `logs/<id>.txt` | entra no Context-Aware |
| 3. Rodar LLM | `python scripts/run_llm.py --provider anthropic --model claude-opus-5-5` | `results/<modelo>/` |
| 4. QP1 | `python scripts/metrics_qp1.py --model <ID>` | P/R/F1, micro/macro, MCC, baseline |
| 5. Reproduzir original | `python scripts/reexec.py baseline --id c01 --runs 300` | `results/reexec/` |
| 6. Aplicar fix da LLM | `python scripts/reexec.py fix --id c01 --model <ID> --mode context_aware --runs 300` | Pass@1, flip |
| 7. QP2/QP3 | `python scripts/qp2_qp3.py --model <ID>` | overlap, masks vs elimina, flip |
| 8. Kappa | `python scripts/kappa.py make` -> colega preenche -> `score` | kappa |
| 9. Contaminação | `python scripts/split_cutoff.py --cutoff AAAA-MM-DD` | grupos pre/pos cutoff |
| 10. Mineração ampliada | `GITHUB_TOKEN=... python scripts/mine_github.py` | `data/candidatos_prs.csv` |

## Decisões e limitações a declarar no artigo
- **Anti-vazamento:** o diff do Context-Aware é do último commit anterior ao fix que tocou o arquivo de teste, nunca o do fix.
- **Tamanho de amostra:** com taxa 2/300, 50 execuções detectam a falha em só ~28%; 300 em ~87%; 95% exige ~448 (`reexec.py n --p 0.0067`).
- **AUC e QP3** precisam de testes estáveis de controle (não existem no CSV). Crie `data/controles.csv` com testes estáveis dos mesmos módulos e rode `reexec.py` neles após aplicar as refatorações da LLM.
- **Baseline** (`baseline.py`) é uma heurística simples; trocar/estender por ferramenta estática se houver tempo.
- Heurística `is_masking` (skip/xfail, limite mais folgado, assert removido) é aproximação: validar manualmente uma amostra.
- Casos não reproduzidos entram como "não reproduzido" e ficam fora da Taxa de Reversão.
- Terminologia: "Passo 1" = Pass@1.
