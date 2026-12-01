# Detecção e Mitigação de Testes Flaky com LLMs: um estudo empírico em projetos Python

**Disciplina:** Fundamentos de Testes de Software — 2026.2
**Equipe:** Aline Acioly, Gabriel Matias, Guímel Filipe e Henrique Carvalho
**Repositório:** https://github.com/aline-acioly/flaky-llm

## Resumo

Testes *flaky* passam e falham sobre o mesmo código, o que invalida o pressuposto de determinismo da verificação dinâmica e mina a confiança na integração contínua. Este trabalho investiga em que medida um modelo de linguagem de grande porte (LLM) consegue (i) diagnosticar a causa raiz de testes instáveis, (ii) corrigi-los e (iii) fazê-lo sem introduzir nova instabilidade. Mineramos 29.991 commits de três projetos Python amplamente usados (pytest, flask e requests) e curamos manualmente 27 casos reais de correção de *flakiness*. Classificamos cada caso pela taxonomia de Luo et al. e pelo tipo de correção: se ela elimina a causa ou apenas contorna o sintoma. Avaliamos o Claude Opus 5.5 com dois níveis de contexto (Zero-Shot e Context-Aware) e comparamos o resultado com um baseline de palavras-chave. Os dados mostram que 13 das 27 correções humanas apenas contornam o sintoma (6 de 8 nos casos de tempo), o que torna o patch humano um gabarito fraco para medir correções. O piloto de reexecução mostrou que 50 repetições são insuficientes e que a falha só se manifesta sob carga. Na QP1, o LLM acertou a categoria da causa em 77,8% dos casos no modo Zero-Shot (macro-F1 = 0,65; MCC = 0,74), contra 40,7% do baseline (MCC = 0,27). Surpreendentemente, o contexto adicional piorou o resultado (70,4%; MCC = 0,66). Todas as 54 correções geradas são código Python válido, e o LLM declarou contornar o sintoma em só 1 a 3 dos 27 casos, contra 13 dos desenvolvedores. No único caso reexecutado, ambas as correções do LLM levaram o teste de 5 falhas em 300 execuções sob carga para 0 em 600. O custo estimado das 54 respostas arquivadas foi de US$ 1,76.

**Palavras-chave:** testes flaky; modelos de linguagem de grande porte; reparo automático de testes; Python; estudo empírico.

## 1. Introdução

A execução de um caso de teste sobre um estado invariante do programa deveria produzir sempre o mesmo veredito. Testes *flaky* (instáveis) quebram esse pressuposto: o mesmo teste, sobre o mesmo código, ora passa, ora falha. Na prática, desenvolvedores passam a reexecutar falhas até que "fiquem verdes", ignoram alarmes reais e perdem confiança na suíte (Luo et al., 2014; Parry et al., 2021).

À luz do modelo RIP (*Reachability, Infection, Propagation*; Ammann e Offutt), a instabilidade tem uma assinatura característica. O trecho defeituoso é **sempre alcançado**, mas a **infecção** do estado depende de fatores fora do controle do teste, como escalonamento de threads, relógio, rede ou ordem de execução. Por isso a **propagação** até o oráculo é intermitente. Diagnosticar a causa exige, portanto, raciocinar sobre o que *poderia* variar entre execuções, algo difícil de capturar com análises estáticas simples.

LLMs vêm sendo propostos para tarefas de manutenção de testes, como classificar categorias de *flakiness* e sugerir reparos (Fatima et al., 2024). Ainda faltam evidências em projetos Python reais sobre três pontos: se o modelo identifica a causa, se a correção funciona e se ela elimina a causa ou apenas esconde o sintoma. Este estudo investiga três questões de pesquisa:

- **QP1 (Diagnóstico):** quão bem um LLM diagnostica a categoria da causa raiz de testes *flaky*, comparado a uma abordagem tradicional?
- **QP2 (Correção):** o LLM gera correções que executam e estabilizam o teste? Quão próximas elas são das correções humanas, e quantas eliminam a causa em vez de contorná-la?
- **QP3 (Injeção):** com que frequência as correções do LLM introduzem nova instabilidade?

**Contribuições:** (i) um conjunto curado de 27 casos reais de correção de *flakiness* em pytest, flask e requests, com categoria e tipo de correção; (ii) um protocolo de reexecução controlada que varia a ordem **e a carga** da máquina; (iii) uma avaliação de LLM em dois níveis de contexto; e (iv) scripts e dados públicos para replicação.

## 2. Motivação

**Exemplo real.** O teste `TestPDB::test_pdb_and_capsys` do pytest (caso C01) inicia um processo filho com o depurador, envia um comando e, logo após ver a saída esperada, envia EOF:

```python
child = pytester.spawn_pytest(str(p1))
child.expect("test_1")
child.send("capsys.readouterr()\n")
child.expect("hello1")
child.sendeof()          # EOF enviado antes de o pdb voltar ao prompt
child.read()
```

Se o pdb ainda está processando o comando, o EOF se perde e o filho fica esperando entrada até o *timeout* do pexpect. A falha ocorria em cerca de 1 a cada 85 execuções no CI. No nosso piloto, ela apareceu 2 vezes em 300 execuções, e só com a máquina sobrecarregada (Seção 4.2). A correção dos mantenedores (commit `7edc6b039`, out/2026) espera o próximo prompt `(Pdb)` antes do EOF. Essa correção **elimina a causa**: sincroniza o teste com o processo em vez de torcer para que ele seja rápido.

**Limitações das práticas atuais.** O mesmo commit corrigiu um segundo teste (C02), mas de outra forma: o limite de tempo foi **afrouxado de 0,1 s para 0,3 s**. Essa correção **contorna o sintoma**, porque o não-determinismo continua e o teste só tolera mais variação. No nosso conjunto, 13 das 27 correções humanas são desse tipo: limites mais folgados, asserções removidas, `skip` ou `xfail`.

**Consequências.** (1) Testes contornados continuam frágeis e podem voltar a falhar em máquinas mais lentas. (2) Testes marcados como `skip`/`xfail` deixam de verificar o comportamento. (3) Para quem avalia ferramentas de reparo, usar o patch humano como gabarito **premia quem esconde o sintoma** e penaliza quem resolve a causa. Esta última observação orientou o desenho da nossa QP2.

## 3. Metodologia

### 3.1 Objetivo

Seguindo o modelo GQM: **analisar** um LLM **com o propósito de** avaliar sua capacidade de diagnóstico e reparo **com respeito a** testes *flaky* reais **do ponto de vista** do desenvolvedor que mantém a suíte, **no contexto de** projetos Python de código aberto.

### 3.2 Seleção da amostra

**Projetos.** Escolhemos projetos Python de grande porte e ampla adoção, com CI ativo, suítes xUnit (pytest/unittest) e correções de *flakiness* confirmadas: **pytest-dev/pytest**, **pallets/flask** e **psf/requests**.

**Mineração.** Varremos o histórico completo de cada repositório (`git log -i -E --grep`) com os termos *flaky, flakey, non-deterministic, race condition, random failure, intermittent, unstable test, sporadic*. No requests nenhum commit usa esses termos, então ampliamos a busca para *socket, timeout* e testes que dependem de internet. Cada commit retornado foi conferido manualmente. Descartamos merges que repetem o título do PR, mudanças de documentação e usos da palavra em outro contexto. Tentativas sucessivas de corrigir a mesma causa foram agrupadas em um único caso.

| Repositório | Commits | Retornados pela busca | Casos confirmados |
|---|---:|---:|---:|
| pytest-dev/pytest | 17.929 | 77 | 21 |
| pallets/flask | 5.566 | 4 | 3 |
| psf/requests | 6.496 | 0 | 3* |
| **Total** | **29.991** | **81** | **27** |

\* encontrados com a busca ampliada.

**Classificação.** Cada caso recebeu (a) uma **categoria de causa** baseada na taxonomia de Luo et al. (2014), entre 10 categorias (Tempo, Concorrência, Coleção sem ordem, Rede, Dependência de ordem, Vazamento de recurso, Dependência de plataforma, Espera assíncrona, Aleatoriedade e Dependência de ambiente), e (b) o **tipo de correção**: *corrige a causa* (ordenar coleção, simular tempo com mock, sincronizar) ou *contorna o sintoma* (limite mais folgado, asserção removida, skip/xfail). A segunda anotação foi realizada por um subagente do Codex em uma sessão nova, sem o histórico da revisão anterior. Ele recebeu a taxonomia, os identificadores dos testes e os commits. Examinou os diffs e registrou as 27 decisões antes da comparação com a curadoria humana. Calculamos o kappa de Cohen separadamente para cada dimensão.

### 3.3 Coleta de dados

1. **Estado vulnerável.** Para cada caso, o código é extraído do estado imediatamente anterior à correção (`commit~1`). Quando o CSV indica só o módulo ou a classe, usamos as funções que o patch de correção alterou.
2. **Prompts.** Usamos duas estratégias (`scripts/prompts.py`):
   - **Zero-Shot:** papel de especialista em QA e apenas o código da função.
   - **Context-Aware:** papel de pesquisador sênior de QA, a função, as fixtures do módulo, os logs de CI (quando disponíveis) e o diff do último commit que tocou o arquivo **antes** da correção. O diff do próprio fix nunca é enviado, para evitar vazamento da resposta.

   Nos dois casos o modelo responde em JSON com `is_flaky`, `categoria`, `root_cause`, `fix_type` e `fixed_test_code`. São 27 casos × 2 estratégias = **54 prompts**.
3. **Modelo.** Usamos o Claude Opus 5.5 (`claude-opus-5-5`) via API da Anthropic, com *effort* `medium` (padrão do modelo) e uma execução por prompt. Esse modelo não aceita o parâmetro `temperature`, então a reprodutibilidade vem de fixar modelo, *effort* e prompts, e as respostas brutas ficam salvas em `results/`.
4. **Reexecução controlada.** O teste é executado isoladamente no `commit~1`, antes e depois de aplicar a correção do LLM, com pytest-repeat (repetições), pytest-xdist (paralelismo) e pytest-randomly (ordem). Cada execução ocorre **sem e com sobrecarga de CPU**, com 300 repetições em cada condição (`scripts/reexec.py`). O protocolo foi aplicado ao caso que reproduz a falha fora do CI original (C01). Os demais são marcados como "não reproduzidos" e excluídos da Taxa de Reversão.
5. **Baseline.** O baseline tradicional é uma heurística de palavras-chave sobre o nome do teste e do módulo (`scripts/baseline.py`), por exemplo *timeout/sleep* → Tempo e *thread/lock* → Concorrência. Quando nenhuma regra casa, ele prevê a classe majoritária.

### 3.4 Métricas

| QP | Métrica | Definição |
|---|---|---|
| QP1 | Precisão, Revocação, F1 (por categoria, micro e macro) | acerto da categoria prevista frente à curada |
| QP1 | MCC | correlação multiclasse, robusta ao desbalanceamento |
| QP2 | Pass@1 | a primeira correção gerada coleta e executa sem erro |
| QP2 | Taxa de Reversão (*flip rate*) | fração dos casos reproduzidos que passam em 100% das reexecuções após a correção |
| QP2 | Overlap textual | similaridade (difflib) entre o diff do LLM e o patch humano |
| QP2 | Similaridade AST | quanto da função original a correção do LLM preserva |
| QP2 | Proporção corrige/contorna | tipo da correção do LLM (autodeclarado e pela heurística `is_masking`) frente ao humano |
| QP3 | Taxa de Injeção de Instabilidade | fração de testes estáveis de controle que passam a falhar após a refatoração do LLM |
| QP3 | Custo | latência por chamada e tokens de entrada e saída |

A AUC, prevista na Entrega 2, exige testes estáveis rotulados como controle e um escore de probabilidade. Como a amostra só contém testes instáveis, ela fica condicionada à criação de `data/controles.csv` (ver Seção 6).

## 4. Resultados

### 4.1 Caracterização dos casos

| Categoria | Corrige a causa | Contorna | Total |
|---|---:|---:|---:|
| Tempo | 2 | 6 | 8 |
| Concorrência | 2 | 2 | 4 |
| Coleção sem ordem | 3 | 0 | 3 |
| Rede | 1 | 2 | 3 |
| Dependência de ordem | 2 | 0 | 2 |
| Dependência de plataforma | 2 | 0 | 2 |
| Vazamento de recurso | 0 | 2 | 2 |
| Espera assíncrona | 1 | 0 | 1 |
| Aleatoriedade | 0 | 1 | 1 |
| Dependência de ambiente | 1 | 0 | 1 |
| **Total** | **14** | **13** | **27** |

Problemas de **tempo** são os mais comuns (8/27), e neles os desenvolvedores contornam mais do que corrigem (6 de 8). **Coleção sem ordem** e **dependência de ordem**, ao contrário, foram sempre corrigidas na causa: trocar `set` por estrutura ordenada é barato e definitivo. Em 21 dos 27 casos só o código de teste foi alterado; em 4, só o código de produção; em 2, ambos. A amostra é desbalanceada: 21 dos 27 casos (78%) vêm do pytest.

### 4.2 Piloto de reexecução controlada

| Teste | Estado | Workers | Execuções | Falhas |
|---|---|---:|---:|---:|
| test_pdb_and_capsys | commit~1 | 8 (sobrecarga) | 300 | 2 |
| test_pdb_and_capsys | commit~1 | 2 | 300 | 0 |
| test_pdb_and_capsys | após fix | 8 (sobrecarga) | 300 | 0 |
| test_pdb_and_capsys | após fix | 2 | 300 | 0 |
| slow_teardown_does_not_leak | commit~1 | 2 | 50 | 0 |
| slow_teardown_does_not_leak | após fix | 2 | 50 | 0 |

O ambiente foi Linux, Python 3.13 e 2 CPUs. Com taxa de falha p ≈ 0,67%, 50 execuções detectam a instabilidade com só ≈ 28% de probabilidade, e 300 com ≈ 87%. Para 95% são necessárias ≈ 448 execuções (`reexec.py n --p 0.0067`).

**Concordância entre a curadoria humana e a anotação cega por IA.** Houve acordo em 24/27 casos para a categoria da causa (88,9%, κ = 0,869) e em 26/27 para o tipo de correção (96,3%, κ = 0,926). As categorias divergiram em C05, C10 e C17. Em C17, a curadoria registrou aleatoriedade. O subagente atribuiu a falha ao tempo porque a mesma entrada excedeu o prazo em apenas uma das execuções. A única divergência sobre o tipo de correção ocorreu em C22. A curadoria considerou que a trava corrigia a causa. O subagente considerou a mudança um contorno, porque adquirir a trava ainda permite que o teste prossiga antes de a tarefa em segundo plano iniciar. Essa interpretação decorre da leitura do patch. [Relato do pytest sobre C17](https://github.com/pytest-dev/pytest/issues/3707).

Os rótulos usados no cálculo estão em `data/anotacao_cega.csv`. As justificativas e incertezas por caso estão em `data/anotacao_ia_cega.csv`. O comando `python scripts/kappa.py score` reproduz os dois coeficientes. A revisão exploratória anterior, feita com exposição parcial aos resultados, está arquivada separadamente em `data/anotacao_ia.csv`.

### 4.3 QP1: Diagnóstico

| Abordagem | Acurácia | micro-F1 | macro-F1 | MCC |
|---|---:|---:|---:|---:|
| Baseline (palavras-chave) | 0,407 | 0,407 | 0,340 | 0,272 |
| LLM Zero-Shot | **0,778** | **0,778** | **0,650** | **0,739** |
| LLM Context-Aware | 0,704 | 0,704 | 0,534 | 0,659 |

F1 por categoria (suporte entre parênteses):

| Categoria | Baseline | Zero-Shot | Context-Aware |
|---|---:|---:|---:|
| Tempo (8) | 0,50 | 0,89 | 0,84 |
| Concorrência (4) | 0,00 | 0,86 | 0,67 |
| Coleção sem ordem (3) | 0,33 | 1,00 | 1,00 |
| Rede (3) | 0,40 | 0,86 | 1,00 |
| Dependência de ordem (2) | 0,00 | 0,50 | 0,00 |
| Dependência de plataforma (2) | 0,50 | 0,00 | 0,00 |
| Vazamento de recurso (2) | 0,00 | 0,40 | 0,33 |
| Espera assíncrona (1) | 0,67 | 1,00 | 1,00 |
| Aleatoriedade (1) | 0,00 | 0,00 | 0,00 |
| Dependência de ambiente (1) | 1,00 | 1,00 | 0,50 |

O baseline acerta bem Tempo (revocação 0,75), porque nomes como *timing* e *duration* são explícitos. Ele zera, porém, Concorrência, Dependência de ordem e Vazamento de recurso, cujos nomes de teste não revelam a causa. O LLM supera o baseline justamente nessas categorias, com destaque para Concorrência (0,00 → 0,86) e Coleção sem ordem (0,33 → 1,00), que exigem ler o código e não só o nome.

Na comparação dos mesmos 27 casos, os dois prompts acertaram 18 e erraram 5. O Zero-Shot acertou sozinho 3 casos, e o Context-Aware acertou sozinho 1. A diferença de acurácia corresponde, portanto, a dois acertos nesta amostra.

**Erros.** O LLM nunca acertou **Dependência de plataforma** (0/2), mesmo com o contexto adicional. Esses casos dependem de algo que não está no código: em C25, `listen(0)` só falha em plataformas que levam o *backlog* ao pé da letra (ex.: Linux em alpha e riscv); em C15, a falha só ocorria no Python 2 em Windows (AppVeyor). O modelo os atribuiu a Rede ou Vazamento de recurso, categorias plausíveis vendo apenas o código. **Aleatoriedade** (C17, um teste com Hypothesis) foi classificada como Tempo nos dois modos. Vários erros caem em fronteiras ambíguas da taxonomia: C08 (Concorrência → Tempo) é um teste de *timeout* do faulthandler, e C18 (Dependência de ordem → Dependência de ambiente) é um diretório de cache compartilhado entre testes.

**Detecção.** O LLM rotulou todos os 54 prompts como *flaky* (`is_flaky = true`). Como a amostra contém só testes instáveis, isso não mede especificidade. Sem testes estáveis de controle, não é possível calcular a AUC (Seção 6).

**Data de corte.** Os 2 casos posteriores à data de corte do modelo foram acertados nos dois modos (2/2). Nos 25 anteriores, a acurácia foi de 76% (Zero-Shot) e 68% (Context-Aware). Com n = 2, essa diferença não permite conclusões. Além disso, os dois casos posteriores têm correção coescrita pelo próprio modelo (Seção 6).

### 4.4 QP2: Correção

| Estratégia | Python válido | LLM contorna (autodeclarado) | LLM contorna (heurística) | Humano contorna (curado) | Overlap textual com patch humano | Similaridade AST com o original |
|---|---:|---:|---:|---:|---:|---:|
| Zero-Shot | 27/27 | 3/27 (11%) | 3/27 (11%) | 13/27 (48%) | 0,313 | 0,781 |
| Context-Aware | 27/27 | 1/27 (4%) | 2/27 (7%) | 13/27 (48%) | 0,257 | 0,733 |

- **Python válido** é a versão estática do Pass@1, aplicada aos 27 casos: o código gerado é sintaticamente válido e substitui a função original. A versão dinâmica (executar o teste corrigido) foi feita no caso reproduzível (abaixo).
- **Overlap textual** é a similaridade (difflib) entre o diff do LLM e o patch humano. **Similaridade AST com o original** mede quanto da função original o LLM preservou (1 = nada mudou).
- A heurística automática `is_masking` marcou 37% dos patches humanos como "contorna", contra 48% na curadoria manual. Ela subestima o mascaramento, porque não detecta, por exemplo, o arredondamento de um valor medido.

**O LLM contorna muito menos que os humanos.** O modelo só declarou contornar o sintoma em casos em que os humanos também contornaram (3 dos 13 no Zero-Shot; 1 dos 13 no Context-Aware). Em nenhum caso em que o humano eliminou a causa o LLM preferiu contornar. Nos outros 10 a 12 casos contornados pelos humanos, o LLM propôs eliminar a causa, por exemplo com relógio simulado em vez de limite de tempo mais folgado. O overlap textual baixo (0,26–0,31) é coerente com isso: correções diferentes da humana, e não necessariamente piores.

**Reexecução controlada (C01).** O C01 é o caso que reproduz a falha fora do CI original. Foi executado 300 vezes sem carga (16 workers) e 300 vezes com sobrecarga (64 workers, com processos ocupando todos os núcleos), em Linux (WSL), Python 3.13 e 16 CPUs:

| Versão do teste | Sem carga | Com sobrecarga | Pass@1 |
|---|---:|---:|:---:|
| Original (commit~1) | 0/300 | **5/300** | — |
| Correção LLM Zero-Shot | 0/300 | 0/300 | sim |
| Correção LLM Context-Aware | 0/300 | 0/300 | sim |

As duas correções do LLM **contêm a correção humana** (esperar o prompt `(Pdb)` antes de enviar EOF) e acrescentam uma segunda sincronização antes de enviar o comando. A Taxa de Reversão no caso reproduzível é 1/1 nos dois modos.

### 4.5 QP3: Injeção de instabilidade e custo

**Injeção.** No caso reexecutado, nenhuma das correções introduziu falhas (0 em 600 execuções cada). A medição prevista na Entrega 2, a taxa de injeção sobre testes estáveis de controle, não foi realizada, porque a amostra não inclui controles (Seção 6). Logo, a QP3 fica respondida apenas de forma preliminar.

**Custo.**

| Estratégia | Latência média | Tokens de entrada | Tokens de saída |
|---|---:|---:|---:|
| Zero-Shot | 10,9 s | 20.027 | 32.737 |
| Context-Aware | 13,7 s | 48.443 | 41.464 |

Somamos os tokens de cada uma das 54 respostas arquivadas uma vez. Pelas tarifas registradas no script (US$ 4 por milhão de tokens de entrada e US$ 20 por milhão de tokens de saída), o custo estimado foi de **US$ 1,76**. A saída domina o custo, porque o raciocínio do modelo é cobrado como saída. O Context-Aware usou 2,42 vezes o número de tokens de entrada do Zero-Shot, leva 25% mais tempo e, ainda assim, teve acurácia menor.

## 5. Discussão

**O gabarito humano é imperfeito.** Quase metade das correções humanas contorna o sintoma. Um LLM que elimina a causa, por exemplo trocando um limite de tempo por um relógio simulado, terá *baixo* overlap com um patch que só aumentou o limite, mesmo sendo uma correção melhor. Por isso não tratamos o overlap como medida de qualidade isolada: ele deve ser lido junto com a Taxa de Reversão e com a proporção corrige/contorna. Os resultados confirmam essa preocupação: o LLM contornou o sintoma em 4–11% dos casos, contra 48% dos desenvolvedores, e teve overlap textual baixo (0,26–0,31). Se o overlap fosse a única métrica, o LLM pareceria pior justamente por propor correções mais profundas. Ainda falta, porém, verificar dinamicamente se essas correções mais profundas funcionam nos casos antigos: só o C01 foi reexecutado.

**Corrigir a causa é mais caro para quem mantém o projeto.** Os humanos contornaram principalmente em casos de Tempo (6 de 8). Simular o relógio ou sincronizar processos exige mais mudança de código e mais revisão do que aumentar um limite. Para o LLM, esse custo não existe, o que pode explicar sua preferência pela correção da causa. Em contrapartida, correções maiores aumentam o risco de mudar o comportamento verificado, risco que a QP3 deveria medir com testes de controle.

**A instabilidade depende do ambiente, não só do código.** No piloto, a mesma falha não aparece com 2 workers e aparece com 8. Isso é coerente com o modelo RIP: o trecho é sempre alcançado, mas a infecção depende do escalonamento. O pytest-randomly perturba apenas a ordem, então protocolos que não variam a carga subestimam a *flakiness*. Isso afeta também a validação de correções: um "0 falhas em 50 execuções" não prova estabilidade.

**Mais contexto não ajudou e chegou a atrapalhar.** A hipótese era que logs e histórico ajudariam nas categorias que dependem da execução (Concorrência, Espera assíncrona). O resultado foi o oposto: o Context-Aware caiu de 77,8% para 70,4% de acurácia, perdendo em Concorrência (0,86 → 0,67), Dependência de ordem (0,50 → 0,00) e Dependência de ambiente (1,00 → 0,50). A explicação mais provável é que, na prática, **nenhum caso teve logs de CI disponíveis**: os logs dos casos antigos não estão mais acessíveis. O "contexto" se resumiu a fixtures do módulo e ao diff de um commit anterior. Esse diff costuma não ter relação com a causa, e o modelo passou a usá-lo como pista. Dois dos novos erros (C06 e C18) passaram a apontar "Dependência de ambiente" a partir de detalhes das fixtures: o diretório de cache do pytest não está isolado e herda o do ambiente externo. No C18, esse diagnóstico coincide com a correção humana ("isolar `cache_dir`"). O erro está no rótulo, não na causa, o que indica que a acurácia por categoria subestima a qualidade do diagnóstico em fronteiras ambíguas da taxonomia. Conclusão prática: contexto irrelevante funciona como ruído. Antes de concluir que contexto não ajuda, é preciso testá-lo com logs de falha reais.

**Algumas causas não estão no código.** O LLM errou todos os casos de Dependência de plataforma. A informação decisiva (uma arquitetura específica, o Python 2 no Windows) só existe no ambiente em que a falha ocorreu, o que reforça a necessidade de logs de execução no prompt.

**Implicações práticas.** (1) Ferramentas de reparo devem ser avaliadas pela estabilidade obtida e pelo tipo de correção, não pela semelhança com o patch humano. (2) Times devem desconfiar de correções que só aumentam limites ou marcam `xfail`, venham elas de humanos ou de LLMs. (3) O uso de LLMs nessa tarefa já é real: o commit que corrigiu C01 e C02 tem o Claude Opus 5.5 como coautor.

## 6. Ameaças à validade

- **Contaminação (validade interna).** Os commits são públicos e podem estar no treino do modelo. Separamos os casos pela data de corte do modelo (`split_cutoff.py`): 25 são anteriores e só 2 são posteriores (C01 e C02). Além disso, **esses 2 casos foram corrigidos com coautoria do próprio Claude Opus 5.5**. O gabarito deles foi escrito pelo modelo avaliado, o que tende a inflar o overlap e impede usá-los como grupo "limpo". Reportamos esses casos separadamente.
- **Classificação manual (validade de construto).** Categoria e tipo de correção foram atribuídos por uma pessoa. A segunda anotação foi feita por IA, cega aos rótulos da equipe. Os coeficientes estimam a concordância humano–IA. A concordância entre dois integrantes permanece sem estimativa. Os erros do LLM em fronteiras da taxonomia (C08, C18) sugerem que algumas categorias se sobrepõem, o que também pode reduzir a concordância entre humanos.
- **Heurísticas.** A heurística `is_masking` e o baseline por palavras-chave são aproximações. Validamos a heurística contra a curadoria manual dos 27 patches humanos: concordância de 81,5% (kappa = 0,63). Nos patches humanos, a heurística deixou de detectar quatro contornos e indicou contorno em uma correção da causa. A direção do erro nos patches do LLM permanece desconhecida.
- **Contexto sem logs.** A estratégia Context-Aware foi aplicada sem logs de CI, que não estavam disponíveis para nenhum caso. Ela avalia, portanto, apenas "código + fixtures + histórico", e não o desenho completo previsto na Entrega 2.
- **Reexecução de um único caso.** A Taxa de Reversão e o Pass@1 dinâmico foram medidos só no C01, o único caso reproduzível no tempo do estudo. Os demais casos dependem de versões antigas do Python e das bibliotecas, ou de plataformas específicas.
- **Baseline simples.** O baseline por palavras-chave é deliberadamente simples. Um baseline mais forte (ex.: FlakeFlagger, iDFlakies) fica como trabalho futuro.
- **Não determinismo do LLM.** Fizemos uma execução por prompt com *effort* fixo (`medium`), limitada por orçamento (US$ 5). Repetir as chamadas daria a variância entre execuções.
- **Amostra (validade externa).** n = 27, com 78% dos casos do pytest. As métricas por categoria se baseiam em 1 a 8 casos, então o estudo é exploratório e não generaliza para outros ecossistemas.
- **Reprodutibilidade.** Casos de 2015 a 2018 dependem de versões antigas do Python e de bibliotecas. Eles entram na QP1, que é estática, mas podem ficar fora da Taxa de Reversão. Falhas específicas de Windows ou PyPy podem não reproduzir em Linux.

## 7. Trabalhos relacionados

**Estudos empíricos.** Luo et al. (2014) analisaram 201 correções de testes *flaky* em projetos Apache e propuseram a taxonomia de causas que adotamos. Gruber et al. (2021) conduziram o primeiro estudo em larga escala de *flakiness* em Python e encontraram a dependência de ordem como causa frequente. Parry et al. (2021) sintetizam a literatura de causas, detecção e mitigação.

**Detecção por reexecução.** DeFlaker (Bell et al., 2018) detecta testes instáveis cruzando falhas com cobertura de código alterado. iDFlakies (Lam et al., 2019) reexecuta suítes em ordens aleatórias para separar testes dependentes de ordem. Shaker (Silva et al., 2020) adiciona ruído de carga para expor *flakiness* de concorrência, mesma intuição que confirmamos no piloto.

**Predição sem reexecução.** FlakeFlagger (Alshammari et al., 2021) prevê *flakiness* a partir de características estáticas e dinâmicas do teste. Flakify (Fatima et al., 2023) usa um modelo de linguagem (CodeBERT) só sobre o código do teste. FlakyCat (Akli et al., 2023) classifica a **categoria** da causa com aprendizado *few-shot*, tarefa análoga à nossa QP1.

**Reparo.** iFixFlakies (Shi et al., 2019) corrige automaticamente testes dependentes de ordem reaproveitando código de outros testes. FlakyFix (Fatima et al., 2024) usa LLMs para prever a categoria de correção e reparar o código do teste.

**Diferencial deste trabalho.** Avaliamos diagnóstico **e** reparo em projetos Python com execução real, variamos a carga na validação e separamos correções que eliminam a causa das que só contornam o sintoma. Essa distinção expõe a fragilidade do patch humano como gabarito.

## 8. Conclusão e trabalhos futuros

Curamos 27 casos reais de testes *flaky* em pytest, flask e requests e avaliamos um LLM no diagnóstico e no reparo desses casos. Três achados independem do modelo: (1) quase metade das correções humanas apenas contorna o sintoma, o que compromete o patch humano como gabarito; (2) a instabilidade pode depender da carga da máquina, e protocolos de 50 repetições sem carga a subestimam; (3) a busca por palavras-chave em mensagens de commit é ruidosa e enviesada para projetos que usam o termo *flaky*.

Sobre o LLM (Claude Opus 5.5): **QP1:** ele diagnostica bem a categoria da causa (77,8% de acurácia; MCC = 0,74, contra 0,27 do baseline), mas falha quando a causa depende da plataforma. O contexto adicional sem logs piorou o resultado. **QP2:** todas as correções são código válido. O modelo prefere eliminar a causa (contorna em 4–11% dos casos, contra 48% dos humanos), e no caso reproduzível as duas correções estabilizaram o teste (5/300 → 0/600). **QP3:** cada correção de C01 passou nas 600 execuções observadas. A amostra não contém testes originalmente estáveis para estimar a taxa de injeção. O custo estimado das chamadas foi de US$ 1,76, ou cerca de 3 centavos e 12 segundos por chamada.

**Trabalhos futuros:** ampliar flask e requests minerando títulos e descrições de PRs e issues (`scripts/mine_github.py`); comparar mais modelos e repetir as chamadas; criar testes estáveis de controle para medir AUC e a injeção de instabilidade; substituir o baseline por ferramentas como FlakeFlagger ou iDFlakies.

## Disponibilidade dos artefatos

Scripts, casos curados (`data/casos_flaky.csv`), prompts (`prompts_out/`), respostas brutas do modelo e resultados (`results/`) estão em https://github.com/aline-acioly/flaky-llm. O `README.md` descreve a ordem de execução.

## Referências

- Akli, A.; Haben, G.; Habchi, S.; Papadakis, M.; Le Traon, Y. FlakyCat: Predicting Flaky Tests Categories using Few-Shot Learning. AST 2023.
- Alshammari, A.; Morris, C.; Hilton, M.; Bell, J. FlakeFlagger: Predicting Flakiness Without Rerunning Tests. ICSE 2021.
- Ammann, P.; Offutt, J. Introduction to Software Testing. 2. ed. Cambridge University Press, 2016.
- Bell, J.; Legunsen, O.; Hilton, M.; Eloussi, L.; Yung, T.; Marinov, D. DeFlaker: Automatically Detecting Flaky Tests. ICSE 2018.
- Fatima, S.; Ghaleb, T. A.; Briand, L. Flakify: A Black-Box, Language Model-Based Predictor for Flaky Tests. IEEE TSE, 2023.
- Fatima, S.; Hemmati, H.; Briand, L. FlakyFix: Using Large Language Models for Predicting Flaky Test Fix Categories and Test Code Repair. IEEE TSE, 2024.
- Gruber, M.; Lukasczyk, S.; Kroiß, F.; Fraser, G. An Empirical Study of Flaky Tests in Python. ICST 2021.
- Lam, W.; Oei, R.; Shi, A.; Marinov, D.; Xie, T. iDFlakies: A Framework for Detecting and Partially Classifying Flaky Tests. ICST 2019.
- Luo, Q.; Hariri, F.; Eloussi, L.; Marinov, D. An Empirical Analysis of Flaky Tests. FSE 2014.
- Parry, O.; Kapfhammer, G. M.; Hilton, M.; McMinn, P. A Survey of Flaky Tests. ACM TOSEM, 2021.
- Shi, A.; Lam, W.; Oei, R.; Xie, T.; Marinov, D. iFixFlakies: A Framework for Automatically Fixing Order-Dependent Flaky Tests. ESEC/FSE 2019.
- Silva, D.; Teixeira, L.; d'Amorim, M. Shake It! Detecting Flaky Tests Caused by Concurrency with Shaker. ICSME 2020.
