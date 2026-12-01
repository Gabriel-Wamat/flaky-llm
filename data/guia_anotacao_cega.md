# Segunda classificação dos testes instáveis

Preencha as duas últimas colunas de [anotacao_cega.csv](anotacao_cega.csv). Consulte os diffs abaixo e o teste indicado na linha correspondente. Para preservar a independência da avaliação, deixe a leitura do artigo, dos slides, da curadoria original e das respostas do modelo para depois de concluir a planilha.

**Categoria da causa.** Identifique o mecanismo que permite ao mesmo teste passar ou falhar sobre a mesma versão do código. Use uma das grafias abaixo.

Tempo, Concorrência, Coleção sem ordem, Rede, Dependência de ordem, Vazamento de recurso, Dependência de plataforma, Espera assíncrona, Aleatoriedade, Dependência de ambiente.

**Tipo da correção.** Use `corrige` quando o patch elimina o mecanismo responsável pela instabilidade. Use `contorna` quando ele tolera a variação, enfraquece a verificação ou deixa de executar o teste afetado. Em commits que alteram vários testes, classifique apenas o teste indicado na linha. Nos casos com várias tentativas, leia a sequência completa.

| Caso | Teste ou módulo | Diff do desenvolvedor |
|---|---|---|
| C01 | `testing/test_debugging.py::TestPDB::test_pdb_and_capsys` | [7edc6b039](https://github.com/pytest-dev/pytest/commit/7edc6b039) |
| C02 | `testing/test_terminal.py::...slow_teardown_does_not_leak` | [7edc6b039](https://github.com/pytest-dev/pytest/commit/7edc6b039) |
| C03 | `src/_pytest/junitxml.py (criação de diretório)` | [3ad434465](https://github.com/pytest-dev/pytest/commit/3ad434465) |
| C04 | `testing/logging/test_reporting.py::test_collection_collect_only_live_logging` | [b47b488e3](https://github.com/pytest-dev/pytest/commit/b47b488e3) |
| C05 | `testing/acceptance_test.py::test_warn_on_async_function` | [c8cfff6de](https://github.com/pytest-dev/pytest/commit/c8cfff6de) |
| C06 | `testing/test_stepwise.py` | [1ae4182e1](https://github.com/pytest-dev/pytest/commit/1ae4182e1) |
| C07 | `src/_pytest/terminal.py (resumo de warnings)` | [94400a68b](https://github.com/pytest-dev/pytest/commit/94400a68b) |
| C08 | `testing/test_faulthandler.py::test_timeout[True]` | [5a5fd01eb](https://github.com/pytest-dev/pytest/commit/5a5fd01eb) |
| C09 | `testing/acceptance_test.py::TestDurations` | [c3e6e2e8c](https://github.com/pytest-dev/pytest/commit/c3e6e2e8c) |
| C10 | `testing/test_faulthandler.py::test_timeout` | [81a9df6ed](https://github.com/pytest-dev/pytest/commit/81a9df6ed) |
| C11 | `testing/test_junitxml.py (testes de tempo)` | [1780924b2](https://github.com/pytest-dev/pytest/commit/1780924b2) |
| C12 | `testing/test_pastebin.py::test_non_ascii_paste_text` | [0db9dade6](https://github.com/pytest-dev/pytest/commit/0db9dade6) |
| C13 | `testing/test_junitxml.py::test_setup_error_captures (tempo)` | [0bccfc44a](https://github.com/pytest-dev/pytest/commit/0bccfc44a), [5d79baf3f](https://github.com/pytest-dev/pytest/commit/5d79baf3f) |
| C14 | `testing/python/fixture.py::test_request_garbage (xdist)` | [480814584](https://github.com/pytest-dev/pytest/commit/480814584) |
| C15 | `testing/python/fixture.py::test_request_garbage (Windows/Py2)` | [fa76a5c8f](https://github.com/pytest-dev/pytest/commit/fa76a5c8f), [5ea647a24](https://github.com/pytest-dev/pytest/commit/5ea647a24) |
| C16 | `testing/acceptance_test.py::TestDurations` | [486ded3fc](https://github.com/pytest-dev/pytest/commit/486ded3fc) |
| C17 | `testing/python/metafunc.py::test_idval_hypothesis` | [6e57d123b](https://github.com/pytest-dev/pytest/commit/6e57d123b) |
| C18 | `testing/test_stepwise.py` | [f8f22d29e](https://github.com/pytest-dev/pytest/commit/f8f22d29e) |
| C19 | `src/_pytest/fixtures.py (reorder_items)` | [a546a612b](https://github.com/pytest-dev/pytest/commit/a546a612b) |
| C20 | `testing/test_tmpdir.py (get_user fallback)` | [04deea3c6](https://github.com/pytest-dev/pytest/commit/04deea3c6) |
| C21 | `testing/test_junitxml.py::test_timing_function` | [438ea8613](https://github.com/pytest-dev/pytest/commit/438ea8613) |
| C22 | `tests/test_cli.py::test_lazy_load_error` | [6d65595a](https://github.com/pallets/flask/commit/6d65595a) |
| C23 | `tests/test_cli.py::test_lazy_load_error (PyPy)` | [b2b60450](https://github.com/pallets/flask/commit/b2b60450) |
| C24 | `src/flask/cli.py::find_best_app` | [cf3089a8](https://github.com/pallets/flask/commit/cf3089a8) |
| C25 | `tests/testserver/server.py` | [b227e3cb](https://github.com/psf/requests/commit/b227e3cb) |
| C26 | `test_requests.py::test_connection_error_invalid_port` | [80aee7a2](https://github.com/psf/requests/commit/80aee7a2) |
| C27 | `tests/test_requests.py::test_auth_is_stripped_on_redirect_off_host` | [5e861033](https://github.com/psf/requests/commit/5e861033) |
