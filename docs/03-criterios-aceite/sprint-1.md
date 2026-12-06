# Critérios de aceite — Sprint 1: executor Docker

| Campo | Valor |
|---|---|
| Status | `Aprovado` — Gate 3 em 2026-11-23 |
| Versão | 1.0 |
| Data | 2026-11-22 |
| Tamanho | M |
| Blocos | B05, B06, B14 (doctor), B01 |

## Objetivo

Qualquer passo com `docker="imagem"` roda em contêiner com logs em tempo real; sem Docker, o sistema explica o que falta.

## Pré-condições (DoR da sprint) — **duras**

- Sprint 0 aprovada. ✔ (gate em 2026-11-25)
- **A1:** Docker Desktop instalado na máquina de referência; `pipeorc doctor` reporta `ready`; `spikes/spike_b_docker/run_task_in_docker.py` executado com sucesso e resultado (tempos) registrado no relatório dos spikes. Fecha o risco K3. ✔ em 2026-12-06: Docker Desktop 29.10.1 instalado; o diagnóstico do spike (B.1) reporta `ready`; o B.2 passou e os tempos estão no relatório dos spikes. O comando `pipeorc doctor` com o motor do Docker é entrega desta sprint (S1-09, S1-12).

## Itens herdados da Sprint 0 (DoR S3)

| Origem | Item | Onde entra |
|---|---|---|
| Ressalva S0-31 | Testar uma tarefa que excede o limite de memória sem derrubar o servidor | Junto com S1-08 (limites de CPU e memória) |
| Débito D-3 | Lockfile Python com separação execução/desenvolvimento e hashes (`uv` ou `pip-tools`) | Item técnico da sprint |
| Débito D-6 | Medir cobertura do código executado em subprocesso | Item técnico da sprint |
| Débito D-8 | Aviso do asyncio no Windows nos testes do executor Local | Item técnico da sprint |

## Itens herdados da Sprint 2 (gate de 2026-11-30)

| Origem | Item | Onde entra |
|---|---|---|
| Ressalva S2-12 | Segredos entregues ao executor Docker só por variável de ambiente do contêiner (`${secret:NOME}` em `params` e em `executor.env`), nunca em arquivo montado, IR ou resposta da API; mascaramento nos logs do contêiner | Junto com os critérios do executor Docker; teste de integração com Docker real |
| Débito D-3 (situação) | `requirements-dev.lock` já foi regenerado na Sprint 2 com `cryptography`, `croniter` e `tzdata`; falta a separação execução/desenvolvimento | Item técnico da sprint |

A ressalva S2-11 (permissão da chave do cofre em Linux) não depende de Docker: fecha quando houver CI em Linux (D-7, D-18).

## Decisões de DoR aprovadas pelo PO (2026-12-06)

| # | Decisão |
|---|---|
| DoR-1 | O SDK do Docker para Python (`docker`) é dependência obrigatória do produto, instalada junto com ele (não é extra opcional). |
| DoR-2 | Limites padrão por contêiner: 1 GB de memória e 1 CPU, ajustáveis em `[executor.docker]` do `config.toml`. O contêiner é sempre removido ao fim; a opção `keep_failed_containers` (padrão: desligada) mantém os que falharam, para depuração. |
| DoR-3 | Comando do `@container`: texto roda como num terminal (`sh -c`, aceita `\|` e `>`); lista roda direto (imagens sem shell). O diretório `/work` fica disponível com `inputs.json`; `outputs.json` é opcional. |
| DoR-4 | `exemplos/etl_vendas.py` continua só Local. Novo `exemplos/etl_docker.py` com um passo em `python:3.12-slim` que usa um segredo e um `@container` em `alpine`; os itens 2 e 5 do roteiro de demonstração usam esse arquivo. |
| DoR-5 | Débito D-3 com `pip-tools` no `.venv` do projeto: `requirements.lock` (execução) e `requirements-dev.lock` (desenvolvimento), ambos com hashes. |

## Critérios

| ID | Bloco | Critério | Verificação | Status |
|---|---|---|---|---|
| S1-01 | B06 | Pré-condição A1 cumprida e registrada | Inspeção do relatório de spikes | Aceito |
| S1-02 | B06 | Passo com `executor.kind = docker` roda em contêiner da imagem indicada com: diretório da tentativa em `/work` (rw), pacote `pipeorc.runner` em `/opt/pipeorc` (ro) com `PYTHONPATH`, projeto do usuário em `/work/project` (ro) quando `code.kind = module`; `outputs.json` lido ao fim | `tests/docker/test_docker_executor.py` | Aceito |
| S1-03 | B06 | O runner funciona em imagem Python **sem nada do produto instalado** (`python:3.12-slim`), provando o "runner montado" | `tests/docker/test_plain_image.py` | Aceito |
| S1-04 | B06 | Imagem ausente: `pull` automático com progresso publicado como eventos (SSE) e visível no `run --watch` e na interface | `tests/docker/test_pull.py` + Demo | Aceito |
| S1-05 | B06 | Logs do contêiner em streaming: primeira linha disponível antes do fim do passo; timestamps preservados | `tests/docker/test_logs_stream.py` | Aceito |
| S1-06 | B06 | `env` da IR chega ao contêiner; variáveis do sistema do servidor **não** vazam para o contêiner | `tests/docker/test_env.py` | Aceito |
| S1-07 | B06 | Timeout do passo mata o contêiner e marca `FAILED` com motivo `timeout`; contêiner removido ao fim em qualquer resultado; opção de configuração para manter contêiner em falha (para depuração) | `tests/docker/test_timeout_cleanup.py` | Aceito |
| S1-08 | B06 | Limites de CPU e memória da configuração aplicados ao contêiner (verificar por `inspect`) | `tests/docker/test_limits.py` | Aceito |
| S1-09 | B06 | Rótulos `pipeorc.run` e `pipeorc.task` nos contêineres; `pipeorc doctor` lista contêineres órfãos do produto e oferece limpeza | `tests/docker/test_labels.py` + Comando | Aceito |
| S1-10 | B01 | Tipo `container`: passo sem código Python roda `params.command` na imagem; código de saída → estado | `tests/docker/test_container_type.py` | Aceito |
| S1-11 | B01 | Executor indisponível (Docker ausente/parado): run falha **antes** de iniciar, com a mensagem do `doctor`; passos Local do mesmo run não são iniciados | `tests/integration/test_executor_unavailable.py` | Aceito |
| S1-12 | B08 | `/api/v1/info` expõe o estado dos executores; interface mostra no cabeçalho um indicador (Docker pronto / indisponível com motivo); `doctor` idem | `tests/integration/test_info.py` + Demo | Aceito |
| S1-13 | B06 | Caminhos Windows ↔ contêiner: projeto em pasta com espaços e acentos funciona; caminho absoluto Windows traduzido corretamente | `tests/docker/test_paths_windows.py` (roda em Windows) | Aceito |
| S1-14 | — | Testes `docker` pulam com motivo claro quando Docker está ausente e o `check` continua verde; na máquina de referência eles rodam | Comando (`check` com e sem Docker) | Aceito |
| S1-15 | B05 | Teste de contrato do `Executor` (Protocol): Local e Docker passam no mesmo conjunto de testes de comportamento (run, cancel, health, logs) | `tests/integration/test_executor_contract.py` | Aceito |

## Evidências (preenchidas pelo agente em 2026-12-06 para o gate G1)

Cada verificação abaixo foi executada e passou antes do gate; no gate de 2026-12-06 o PO aceitou os 15 critérios. A coluna "Onde" aponta o local real dos testes. Resultado do `check` completo, com e sem Docker, e das demonstrações: [relatório de testes](../05-testes/sprint-1.md).

| ID | Onde | Resultado |
|---|---|---|
| S1-01 | [Relatório dos spikes](../02-arquitetura/relatorio-spikes.md), seção do spike B | Docker Desktop instalado em 2026-12-06 (motor 29.10.1); diagnóstico B.1 `ready`; B.2 passou, tempos registrados. Risco K3 fechado |
| S1-02 | `tests/docker/test_docker_executor.py` (`test_inline_step_runs_in_container`, `test_module_step_local_docker_local`); `tests/unit/executors/test_docker_fake.py` (`test_spec_mounts_env_labels_and_limits`) | Montagens `/work` (rw), `/pipeorc/run` (ro), `/opt/pipeorc/pipeorc` (ro) com `PYTHONPATH=/opt/pipeorc` e `/work/project` (ro) só para `code.kind = module`; `outputs.json` lido ao fim. Pipeline mista Local → Docker → Local: o passo seguinte, no Local, lê o artefato gerado no contêiner (decisão I-19); o contêiner não consegue escrever na pasta do projeto |
| S1-03 | `tests/docker/test_plain_image.py` (`test_runner_in_plain_python_image`) | O runner roda em `python:3.12-slim` sem nada do produto instalado |
| S1-04 | `tests/docker/test_pull.py` (4 testes); `tests/unit/executors/test_docker_fake.py` (`test_pull_progress_events`, `test_pull_error`); `tests/e2e/test_docker_ui.py` (`test_pull_progress_on_run_page`); demonstração | Imagem ausente é baixada com eventos `pull.progress` no SSE; `run --watch` mostra uma linha a cada 10 %; a página do run mostra a barra. Falha no download: mensagem clara, sem contêiner criado. Demonstração: `python:3.12-slim` baixada em 38,5 s e `alpine:3.20` em 6,6 s, com as linhas no log do passo |
| S1-05 | `tests/docker/test_logs_stream.py` (`test_logs_arrive_while_running`); `tests/unit/executors/test_docker_fake.py` (`test_lines_split_across_chunks`, `test_burst_lines_keep_the_time_they_were_written`, `test_line_time_falls_back_when_docker_clock_is_off`) | A primeira linha chega antes do fim do passo; cada linha guarda o horário em que foi escrita, informado pelo Docker (linhas com 1 s de intervalo ficam com 1 s de intervalo, também as que chegam juntas no início). Ver C-12 na nota de implementação |
| S1-06 | `tests/docker/test_env.py` (`test_env_and_secrets_without_leaks`); `tests/unit/executors/test_docker_fake.py` | O `env` da IR chega; variáveis do servidor (inclusive `PATH`) não entram no contêiner |
| S1-07 | `tests/docker/test_timeout_cleanup.py` (4 testes) | Tempo limite mata o contêiner e marca `FAILED` com o motivo de tempo limite; contêiner removido em sucesso, falha e tempo limite; `keep_failed_containers = true` mantém o que falhou |
| S1-08 | `tests/docker/test_limits.py` (3 testes) | `inspect` mostra memória, troca (igual à memória) e CPU configurados (256 MB e 0,5 CPU no teste); padrão 1 GB e 1 CPU. Ressalva S0-31: passo que estoura 128 MB falha com "o contêiner excedeu o limite de memória (128m) e foi encerrado" e o servidor segue atendendo |
| S1-09 | `tests/docker/test_labels.py` (`test_labels_during_run`, `test_doctor_lists_and_cleans_orphans`); `tests/unit/executors/test_docker_fake.py` (`test_orphan_rule`, `test_remove_stale_running`); demonstração | Rótulos `pipeorc.run`, `pipeorc.task` (e `managed`, `attempt`, `home`) vistos com `docker ps` durante o passo; nenhum contêiner depois. `pipeorc doctor` lista os esquecidos e `doctor --clean` remove, com confirmação |
| S1-10 | `tests/docker/test_container_type.py` (4 testes); demonstração | Texto roda com `sh -c` (aceita `\|`); lista roda direto; código de saída diferente de 0 → `FAILED`. Demonstração: `arquivar` em `alpine:3.20` leu `/work/inputs.json` |
| S1-11 | `tests/integration/test_executor_unavailable.py` (2 testes); demonstração com o Docker Desktop parado | Run `FAILED` antes de começar, todos os passos `SKIPPED` (inclusive os Local), mensagem do `doctor`. Pipeline só Local roda normalmente com o Docker parado |
| S1-12 | `tests/integration/test_info.py` (2 testes); `tests/e2e/test_docker_ui.py` (2 testes); demonstração | `/api/v1/info` traz o estado e o motivo; cabeçalho mostra "Docker pronto" ou "Docker parado" com o motivo num clique; `doctor` mostra a mesma frase |
| S1-13 | `tests/docker/test_paths_windows.py` (2 testes) | Projeto em `Meus Projetos\pipeline de ação` roda em contêiner; caminho absoluto do Windows traduzido para o do contêiner |
| S1-14 | `check` completo com e sem Docker | Com Docker: os testes `docker` rodam e o `check` fica verde. Sem Docker (variável `PIPEORC_TEST_DOCKER=off`, e de novo com o Docker Desktop realmente parado): os 32 testes pulam com o motivo ("Docker indisponível (not_running): Docker Desktop está instalado mas não está em execução…") e o `check` fica verde |
| S1-15 | `tests/integration/test_executor_contract.py` (6 testes × Local e Docker) | Os dois executores passam no mesmo conjunto: sucesso com saída e logs, exceção com traceback do código do usuário, tempo limite, cancelamento, saúde, cancelar tentativa desconhecida |

### Itens herdados

| Item | Resultado |
|---|---|
| Ressalva S0-31 | Atendida (S1-08) |
| Ressalva S2-12 | Atendida: segredo em `params` e no meio de `executor.env` chega só por variável, mascarado no log, ausente de `task.json`, `inputs.json` e das respostas da API (`tests/docker/test_env.py`). Demonstração: `conectando em ***` |
| D-3 | Atendido: `requirements.lock` e `requirements-dev.lock` com hashes (`pip-tools`) |
| D-6 | Atendido: cobertura mede o código em subprocesso |
| D-8 | Mitigado: transporte fechado ao fim; o aviso não apareceu em nenhuma execução desta sprint |

## Fora do escopo

Build de imagem a partir de Dockerfile do projeto (Fase 2), `compose` como unidade (Futuro), ~~segredos em `env`~~ (entraram pela ressalva S2-12, aprovada no gate da Sprint 2 em 2026-11-30).

## Roteiro de demonstração do gate (G1)

1. `pipeorc doctor` com Docker `ready`.
2. Rodar `etl_docker` (DoR-4): o passo `carregar` em `python:3.12-slim`, com pull ao vivo na primeira vez, logs em tempo real na interface e no `--watch`.
3. Mostrar `docker ps` durante a execução (rótulos) e após (contêiner removido).
4. Parar o Docker Desktop; disparar o run; ver a falha antes de iniciar, com a mensagem; indicador na interface.
5. O passo do tipo `container` de `etl_docker` rodando um comando simples em `alpine`.
6. `scripts/check` com os testes `docker` executando.

## Registro do gate

| Data | Decisão | Ressalvas |
|---|---|---|
| 2026-12-06 | **Aprovado** pelo PO: S1-01 a S1-15 `Aceito`; itens herdados S0-31, S2-12, D-3 e D-6 atendidos, D-8 mitigado | Nenhuma. No mesmo dia, o PO aceitou a Emenda 1 do ADR-0009 e as propostas P-1 (vai para a Sprint 3) e P-2 (D-8 fechado). O débito D-22 aguarda decisão |
