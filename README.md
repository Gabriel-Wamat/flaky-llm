# Detecção e Mitigação de Testes Flaky com LLMs

Estudo empírico da disciplina Fundamentos de Testes de Software (2026.2). O estudo avalia se um LLM consegue
diagnosticar a causa raiz de testes *flaky* reais em projetos Python e corrigi-los, sem introduzir nova instabilidade.

- **Projetos analisados:** pytest-dev/pytest, pallets/flask, psf/requests
- **Amostra:** 27 casos reais de correção de *flakiness*, curados manualmente a partir de 29.991 commits
- **Modelo avaliado:** Claude Opus 5.5 (`claude-opus-5-5`), com dois prompts: Zero-Shot e Context-Aware (54 prompts)
- [Apresentação em PDF](Testes%20Flaky%20com%20LLMs.pdf) · [Artigo completo](ARTIGO_rascunho.md)

## Kappa de Cohen e arquivos CSV

Um subagente de IA classificou os 27 casos sem acesso aos rótulos da curadoria humana. A comparação entre as duas classificações produziu os seguintes resultados.

| Dimensão | Acordo humano–IA | Kappa de Cohen |
|---|---:|---:|
| Categoria da causa | 24/27 (88,9%) | 0,869 |
| Tipo de correção | 26/27 (96,3%) | 0,926 |

Para reproduzir os dois coeficientes e listar as divergências, execute `python scripts/kappa.py score` na raiz do projeto após instalar as dependências.

| Material | Arquivos |
|---|---|
| Dados usados no kappa | [Curadoria humana](data/casos_flaky.csv) · [Segunda classificação por IA](data/anotacao_cega.csv) · [Justificativas e incertezas por caso](data/anotacao_ia_cega.csv) · [Script de cálculo](scripts/kappa.py) |
| Diagnóstico por caso (QP1) | [Baseline](results/qp1_baseline.csv) · [Zero-Shot](results/claude-opus-5-5/qp1_zero_shot.csv) · [Context-Aware](results/claude-opus-5-5/qp1_context_aware.csv) |
| Correções e reexecução | [Métricas das 54 respostas](results/claude-opus-5-5/qp2_qp3.csv) · [Reexecuções do caso C01](results/reexec/) · [Respostas brutas](results/claude-opus-5-5/) |
| Análises complementares | [Casos por data de corte](data/casos_com_grupo.csv) · [Revisão exploratória anterior, com exposição parcial aos rótulos](data/anotacao_ia.csv) |

## Questões de pesquisa

- **QP1 (Diagnóstico):** o LLM identifica a categoria da causa raiz, comparado a um baseline tradicional?
- **QP2 (Correção):** as correções do LLM executam e estabilizam o teste? Elas eliminam a causa ou só contornam o sintoma?
- **QP3 (Injeção):** as correções do LLM introduzem nova instabilidade?

## Principais resultados

| | Baseline | LLM Zero-Shot | LLM Context-Aware |
|---|---:|---:|---:|
| QP1: acurácia na categoria da causa | 40,7% | **77,8%** | 70,4% |
| QP1: MCC | 0,27 | **0,74** | 0,66 |
| QP2: correções em Python válido | — | 27/27 | 27/27 |
| QP2: correções que só contornam o sintoma | humanos: 13/27 (48%) | 3/27 (11%) | 1/27 (4%) |
| C01 reexecutado sob sobrecarga (falhas/300) | original: 5 | **0** | **0** |

- **Custo estimado das 54 respostas arquivadas:** US$ 1,76, com base nos tokens registrados e nas tarifas usadas pelo script.
- **Context-Aware:** rodou sem logs de CI, que não estavam disponíveis para nenhum caso, e teve desempenho pior que o Zero-Shot.
- **Detalhes:** saídas completas em `results/`.

## Estrutura

```
data/
  casos_flaky.csv        27 casos curados (repo, commit, teste, categoria, tipo de correção)
  casos_com_grupo.csv    casos separados por data de corte do modelo (contaminação)
  anotacao_cega.csv      segunda anotação, feita por IA e comparada à curadoria humana
prompts_out/             54 prompts gerados (C01.json ... C27.json, Zero-Shot e Context-Aware)
results/
  qp1_baseline.*         resultado do baseline por palavras-chave
  claude-opus-5-5/       respostas brutas do LLM, qp1_report.txt, qp2_qp3.csv, qp2_report.txt
  reexec/                reexecução controlada do C01 (original e correções do LLM)
  run_llm.log            log da execução do LLM (latência, tokens, gasto)
scripts/                 pipeline (ver abaixo)
ARTIGO_rascunho.md       texto do estudo
```

## Como reproduzir

### 1. Ambiente

```powershell
python -m venv .venv
.venv\Scripts\activate          # Linux/Mac/WSL: source .venv/bin/activate
pip install -r requirements.txt
```

- Rode sempre a partir da raiz do projeto.
- No Windows, defina `PYTHONUTF8=1` antes dos scripts. No PowerShell: `$env:PYTHONUTF8=1`.
- Os scripts clonam os três projetos em `repos/`, que está no `.gitignore`.

### 2. Acesso à API da Anthropic

Use uma das duas opções:

- **Chave de API:** crie um arquivo `.env` na raiz com `ANTHROPIC_API_KEY=sk-ant-...`. O `.env` está no `.gitignore` e nunca deve ser commitado.
- **Login pelo CLI `ant`:** depois de `ant auth login`, exporte um token temporário antes de rodar:
  `export ANTHROPIC_AUTH_TOKEN="$(ant auth print-credentials --access-token)"`

O Claude Opus 5.5 não aceita `temperature`. A reprodutibilidade vem de fixar modelo, *effort* (`medium`) e prompts, e as respostas brutas ficam salvas em `results/`.

### 3. Pipeline

| Passo | Comando | Saída |
|---|---|---|
| 1. Gerar prompts (27 × 2) | `python scripts/build_prompts.py` | `prompts_out/<id>.json` |
| 2. Rodar o LLM | `python scripts/run_llm.py --provider anthropic --model claude-opus-5-5` | `results/claude-opus-5-5/` |
| 3. QP1 (diagnóstico) | `python scripts/metrics_qp1.py --model claude-opus-5-5` | P/R/F1, micro/macro, MCC e baseline |
| 4. QP2/QP3 (correção) | `python scripts/qp2_qp3.py --model claude-opus-5-5` | `results/claude-opus-5-5/qp2_qp3.csv` |
| 5. Contaminação | `python scripts/split_cutoff.py --cutoff 2026-06-30` | `data/casos_com_grupo.csv` |
| 6. Kappa | `python scripts/kappa.py score` | kappa humano–IA de 0,869 para causa e 0,926 para tipo de correção. [Justificativas por caso](data/anotacao_ia_cega.csv) |
| 7. Mineração ampliada (opcional) | `GITHUB_TOKEN=... python scripts/mine_github.py` | `data/candidatos_prs.csv` |

**Opções do `run_llm.py`:**
- `--effort`: padrão `medium`.
- `--budget`: para o script quando o gasto estimado passa do valor; padrão US$ 4,50.
- `--only C01`: roda só os casos indicados, útil para medir o custo antes.

Respostas já salvas não são refeitas.

### 4. Reexecução controlada (Linux/WSL)

A reexecução usa `pexpect` e só roda em Linux. No WSL, clone os projetos no disco Linux e crie um ambiente com as dependências de teste:

```bash
export FLAKY_REPOS=~/flaky/repos FLAKY_WORKTREES=~/flaky/worktrees
pip install pandas scikit-learn pexpect pytest-xdist pytest-repeat pytest-randomly hypothesis attrs requests xmlschema argcomplete setuptools setuptools-scm
python scripts/reexec.py baseline --id C01 --runs 300                                        # teste original
python scripts/reexec.py fix --id C01 --model claude-opus-5-5 --mode zero_shot --runs 300      # correção do LLM
python scripts/reexec.py fix --id C01 --model claude-opus-5-5 --mode context_aware --runs 300
python scripts/reexec.py n --p 0.0067                                                          # nº de execuções para 95% de detecção
```

Cada rodada executa o teste N vezes sem carga e N vezes com sobrecarga de CPU (4 processos por núcleo). No pytest, o worktree do `commit~1` é instalado em modo editável, para que o teste use o pytest daquela versão.

## Decisões de método

- **Anti-vazamento:** o código vem sempre do `commit~1`. O diff enviado no Context-Aware é o do último commit anterior à correção que tocou o arquivo, nunca o da correção.
- **Casos sem nome de teste no CSV:** quando o caso indica só o módulo ou a classe, usamos as funções alteradas pelo patch de correção.
- **Corrige vs. contorna:** a classificação curada está em `casos_flaky.csv` (`tipo_estrategia`). A heurística automática `is_masking` concordou com ela em 81,5% dos 27 patches humanos (kappa = 0,63).
- **Tamanho da amostra:** com taxa de falha de ~0,7%, 50 execuções detectam a instabilidade em só ~28% das vezes; 300 em ~87%.

## Limitações

- **Amostra:** 27 casos, 78% do pytest.
- **Reexecução dinâmica:** só no C01, o único caso reproduzível. Os demais dependem de versões antigas do Python ou de plataformas específicas.
- **QP3 e AUC:** a QP3 não teve testes estáveis de controle, então a AUC não foi calculada.
- **Contaminação:** os 2 casos posteriores à data de corte do modelo (C01, C02) foram corrigidos com coautoria do próprio Claude Opus 5.5.
- **Variância:** foi feita uma execução por prompt.
