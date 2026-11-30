# Critérios de aceite — Sprint 2: agendamento, confiabilidade e segredos

| Campo | Valor |
|---|---|
| Status | `Aprovado` — Gate 3 em 2026-11-23; **gate da Sprint 2 aprovado em 2026-11-30** |
| Versão | 1.0 |
| Data | 2026-11-22 |
| Tamanho | G |
| Blocos | B09, B01, B12, B10 |

## Objetivo

Pipelines disparam sozinhas por cron, sobrevivem a desligamentos da máquina com política clara, se recuperam de falhas transitórias, e usam segredos sem expô-los. Fecha o MVP.

## Pré-condições (DoR da sprint)

- Sprint 0 aprovada (a Sprint 1 pode estar em paralelo ou concluída; nada aqui depende de Docker). ✔ gate em 2026-11-25.
- Relógio simulável nos testes (injeção de `clock` no agendador e no engine). ✔ previsto no desenho do agendador.
- **Ordem alterada por decisão do PO em 2026-11-25:** a Sprint 2 roda antes da Sprint 1, porque o Docker Desktop ainda não está instalado (pendência A1). A Sprint 1 mantém os itens herdados da Sprint 0.

## Itens técnicos incluídos

| Origem | Item |
|---|---|
| Sprint 0, ponto de atenção do commit | `.gitattributes` fixando quebra de linha LF em `*.sh` para o `scripts/check.sh` continuar executável |
| Arquitetura §2 (cofre) | Dependências novas: `cryptography` (Fernet), `croniter` (cron), `tzdata` (fusos no Windows) |

## Critérios

### Agendamento (B09)

| ID | Bloco | Critério | Verificação | Status |
|---|---|---|---|---|
| S2-01 | B09 | CRUD de agendamentos via API (`/schedules`), CLI (`pipeorc schedules add/list/enable/disable/rm`) e interface; expressão cron validada com mensagem de erro em pt-BR; fuso configurável (padrão: fuso do servidor) | `tests/integration/test_schedules_api.py`, `tests/e2e/test_schedules.py` | Aceito |
| S2-02 | B09 | `schedule=` na tag `@pipeline` cria o agendamento no registro (desabilitado por padrão até o usuário habilitar, ou habilitado — decisão registrada na nota de implementação e refletida na interface) | `tests/integration/test_schedule_from_tag.py` | Aceito |
| S2-03 | B09 | Laço do agendador dispara o run no horário com tolerância de um tique (15 s), calcula `next_fire_at` com `croniter`, grava `last_fire_at`; gatilho do run = `schedule` | `tests/unit/scheduler/test_loop.py` (relógio simulado) | Aceito |
| S2-04 | B09 | Políticas de disparos perdidos após "desligamento": `skip` (padrão) ignora e recalcula; `run_once` cria um run; `run_all` cria um por disparo perdido até o teto configurado | `tests/unit/scheduler/test_missed.py` | Aceito |
| S2-05 | B09 | Sem sobreposição: com `max_parallel_runs = 1` (padrão) um disparo enquanto o anterior roda é pulado (evento registrado) ou enfileirado, conforme configuração da pipeline | `tests/integration/test_overlap.py` | Aceito |

### Confiabilidade do Engine (B01)

| ID | Bloco | Critério | Verificação | Status |
|---|---|---|---|---|
| S2-06 | B01 | Retries: passo com `retries=N` falhando gera até N+1 tentativas (`Attempt` por tentativa), backoff exponencial com teto configurável, estado `RETRY_WAIT` entre elas; sucesso em tentativa posterior conclui normalmente | `tests/integration/test_retries.py` | Aceito |
| S2-07 | B01 | Timeout por passo (IR) e por run (configuração): processo/contêiner morto, `FAILED` com motivo `timeout`, dependentes `SKIPPED` | `tests/integration/test_timeouts.py` | Aceito |
| S2-08 | B01 | Cancelamento (`POST /runs/{id}:cancel`, `pipeorc runs cancel`, botão na interface): tentativas `QUEUED` → `CANCELLED`, `RUNNING` → `Executor.cancel`, run `CANCELLED`; nada mais é despachado | `tests/integration/test_cancel.py` + Demo | Aceito |
| S2-09 | B01 | Limites globais de concorrência (runs e tarefas simultâneas) respeitados sob carga (ex.: 20 runs com limite 3) | `tests/integration/test_concurrency_limits.py` | Aceito |
| S2-10 | B01 | Recuperação após queda: ao iniciar, runs/tentativas `RUNNING` órfãos viram `FAILED` com motivo `server_restart`; agendamentos recalculados | `tests/integration/test_recovery.py` | Aceito |

### Segredos e autenticação (B12)

| ID | Bloco | Critério | Verificação | Status |
|---|---|---|---|---|
| S2-11 | B12 | `pipeorc secrets set/list/rm` e API (`/secrets`, só escrita e listagem de nomes); valor cifrado em repouso (Fernet; inspeção direta do banco não revela o valor); chave em `<dados>/secret.key` com permissão restrita | `tests/integration/test_secrets.py` + Inspeção | Ressalva |
| S2-12 | B12 | `${secret:NOME}` em `executor.env` e `params` é resolvido só no despacho e entregue **apenas** por variável de ambiente ao executor (Local e Docker); nunca aparece em `task.json`, `inputs.json`, respostas da API ou IR | `tests/integration/test_secret_resolution.py` | Ressalva |
| S2-13 | B12 | Mascaramento: valor de segredo conhecido impresso pelo passo aparece como `***` no log armazenado e no stream | `tests/integration/test_secret_masking.py` | Aceito |
| S2-14 | B12 | Segredo inexistente referenciado: run falha antes de iniciar com mensagem que nomeia o segredo | `tests/integration/test_secret_missing.py` | Aceito |
| S2-15 | B12 | Autenticação: token Bearer obrigatório em toda rota exceto `/health`; `pipeorc token create/list/revoke`; token revogado → 401; só o hash no banco; token exibido uma única vez na criação | `tests/integration/test_tokens.py` | Aceito |

### Histórico e retenção (B10)

| ID | Bloco | Critério | Verificação | Status |
|---|---|---|---|---|
| S2-16 | B10 | Histórico de runs com filtros por pipeline, estado e período na API, CLI e interface; detalhe mostra duração por passo e número da tentativa | `tests/integration/test_history.py`, `tests/e2e/test_history.py` | Aceito |
| S2-17 | B10 | Retenção configurável (dias e/ou número de runs por pipeline); `pipeorc runs prune` remove linhas e diretórios de tentativas, com `--dry-run` | `tests/integration/test_prune.py` | Aceito |

## Evidências (preenchidas pelo agente em 2026-11-30 para o gate G2)

O status `Verificado` significa que a verificação abaixo foi executada e passou. A decisão `Aceito` / `Ressalva` / `Reprovado` é do PO no gate. Os arquivos de teste previstos na coluna "Verificação" foram consolidados em menos arquivos; a coluna "Onde" aponta o local real. Resultado do `check` completo e demonstrações: [relatório de testes](../05-testes/sprint-2.md).

| ID | Onde | Resultado |
|---|---|---|
| S2-01 | `tests/integration/test_schedules_api.py` (`test_crud_preview_and_validation`); `tests/integration/test_cli_s2.py` (`test_schedules_commands`); `tests/e2e/test_schedules.py` (formulário, cron inválido, habilitar/editar/excluir); `tests/unit/scheduler/test_cron.py` | CRUD pela API, CLI e interface; cron inválido → 422 com mensagem em pt-BR que bloqueia o envio na interface; fuso padrão `local`, nomes IANA aceitos |
| S2-02 | `tests/integration/test_schedules_api.py` (`test_schedule_from_tags_enabled_and_synced`, `test_register_rejects_invalid_cron_in_definition`); `tests/unit/scheduler/test_loop.py` (`test_sync_from_definition`); `tests/e2e/test_schedules.py` (origem "código") | Decisão registrada (nota de implementação, I-1): cria **habilitado**. A interface mostra a origem "código" e explica o que um novo registro sobrescreve |
| S2-03 | `tests/unit/scheduler/test_loop.py` (`test_fires_on_time_within_one_tick`, `test_timezone_fire`) com relógio simulado; demonstração real | Disparo dentro de um tique, `next_fire_at` e `last_fire_at` gravados, gatilho `schedule`. Demonstração real em 2026-11-30: cron `*/5` disparou às 15:55:14 (tique de 15 s) |
| S2-04 | `tests/unit/scheduler/test_loop.py` (`test_missed_fires_policies`, `test_missed_plus_on_time`); demonstração real com o servidor desligado por 200 s | `skip`, `run_once` e `run_all` (com teto `max_catchup`) conforme o critério. Demonstração real: `skip` perdeu 3 disparos e não recuperou nenhum; `run_once` sem disparo no horário criou 1 run de recuperação logo ao religar. **Para o PO decidir:** quando há também um disparo no horário ao religar, `run_once` não cria um segundo run (I-18). Por isso, o passo 2 do roteiro G2 com cron "a cada minuto" mostra o mesmo número de runs para `run_once` e `skip`. Para ver a diferença, use `*/2` e religue entre 60 s e 120 s depois do disparo perdido |
| S2-05 | `tests/unit/scheduler/test_loop.py` (`test_overlap_skip_and_queue`); `tests/integration/test_reliability.py` (`test_per_pipeline_limit_serializes_then_allows_overlap`); `tests/e2e/test_schedules.py` (`test_max_parallel_runs_can_be_edited`) | Com limite 1, disparo encavalado é pulado (evento `schedule.skipped` e contador) ou enfileirado, conforme `overlap_policy` |
| S2-06 | `tests/integration/test_reliability.py` (`test_retries_with_exponential_backoff_and_retry_wait`); `tests/e2e/test_cancel.py` (tentativas visíveis, espera ao vivo) | 3 tentativas (`FAILED`, `FAILED`, `SUCCESS`), intervalo dobrando a cada tentativa, `RETRY_WAIT` no fluxo de eventos; a nova tentativa entra na fila sem o erro da anterior |
| S2-07 | `tests/integration/test_reliability.py` (`test_task_timeout_fails_and_skips_dependents`, `test_run_timeout_from_configuration`) | Processo morto, `FAILED` com o motivo de tempo limite, dependentes `SKIPPED` — por passo (IR) e por run (configuração) |
| S2-08 | `tests/integration/test_reliability.py` (`test_cancel_running_run_kills_attempt_and_cancels_rest`, `test_cancel_queued_run_and_per_pipeline_limit`); `tests/integration/test_cli_s2.py`; `tests/e2e/test_cancel.py`; demonstração | Run em execução: processo interrompido em menos de 20 s de uma espera de 30 s; run na fila cancelado sem despachar nada. Demonstração: cancelado pela interface com o motivo "cancelado a pedido" |
| S2-09 | `tests/integration/test_reliability.py` (`test_global_concurrency_limit_under_load`) | 20 runs com limite global 3: nunca mais de 3 simultâneos; todos terminam |
| S2-10 | `tests/integration/test_reliability.py` (`test_recovery_after_restart`) | Run `RUNNING` deixado por uma queda → `FAILED` "o servidor foi reiniciado…" na partida seguinte; encerramento normal registra "encerrado" na hora; run `PENDING` reenviado e concluído; agendamentos recalculados no primeiro tique (S2-04) |
| S2-11 | `tests/integration/test_secrets.py` (`test_secret_crud_and_encryption_at_rest`); `tests/integration/test_cli_s2.py` (`test_secrets_commands`); `tests/unit/secrets/test_vault_and_params.py` | Valor cifrado (Fernet): a busca do valor no arquivo do banco e no WAL não o encontra; a API só lista nomes. **Ressalva:** a permissão restrita da chave (`chmod 600`) vale em Linux e macOS, com teste que só roda lá (ainda não executado). No Windows a chave fica na pasta do usuário (`%LOCALAPPDATA%`) e herda a proteção dela; o código não restringe mais que isso |
| S2-12 | `tests/integration/test_secrets.py` (`test_secret_reaches_task_only_by_env_and_is_masked`, `test_secret_helper_from_tags`); `tests/unit/secrets/test_vault_and_params.py` | O valor chega à tarefa só por `PIPEORC_SECRET_NOME`; `task.json`, `inputs.json`, IR e respostas da API têm só o marcador. Executor Docker na Sprint 1 (a resolução de `${secret:}` em `executor.env` já está testada em unidade) |
| S2-13 | `tests/integration/test_secrets.py` | `usando ***` no log armazenado e no fluxo; o valor não aparece. Demonstração: `gravando total=6 com a senha ***` |
| S2-14 | `tests/integration/test_secrets.py` (`test_missing_secret_fails_before_start`) | Run `FAILED` antes de iniciar, tarefas `SKIPPED`, mensagem com o nome do segredo |
| S2-15 | `tests/integration/test_tokens.py` (`test_every_route_except_health_requires_token`, `test_create_list_use_and_revoke`, `test_revoking_cli_token_and_local_reset`); `tests/integration/test_server.py` | As 32 operações da API sem token → 401 no formato único; só `/health` responde. Token exibido só na criação; só o hash no banco (busca do valor no banco e no WAL não o encontra); token revogado → 401; CLI com token revogado sai com código 1 e indica `pipeorc token reset` |
| S2-16 | `tests/integration/test_history.py` (`test_period_filters`); `tests/integration/test_cli_s2.py`; `tests/e2e/test_history.py` (3 testes) | Filtros por pipeline, estado e período na API, CLI e interface; detalhe mostra duração e tentativa por passo |
| S2-17 | `tests/integration/test_history.py` (`test_prune_dry_run_keep_and_days`, `test_prune_uses_configuration_and_skips_active_runs`); `tests/integration/test_cli_s2.py` | `--dry-run` não apaga; `keep` e `days` removem linhas e diretórios; runs ativos nunca são podados; retenção automática pela configuração |

## Fora do escopo

Webhook de entrada e encadeamento de pipelines (Sprint 4), métricas agregadas e alertas (Sprint 4), controle de acesso por papéis (Fase 2).

## Roteiro de demonstração do gate (G2)

1. Agendar `etl_vendas` a cada minuto pela interface; ver dois disparos automáticos.
2. Parar o servidor por 3 minutos; religar com política `run_once`; ver um run de recuperação; repetir com `skip`.
3. Passo com falha intermitente (falha nas 2 primeiras tentativas) concluindo por retry, com as tentativas visíveis na interface.
4. Cancelar um run em andamento pela interface.
5. `pipeorc secrets set DB_URL ...`; passo que usa `${secret:DB_URL}` e imprime o valor: `***` no log; inspecionar `task.json` sem o valor.
6. Revogar o token em uso e mostrar a CLI recebendo 401 com mensagem clara.

## Registro do gate

| Data | Decisão | Ressalvas |
|---|---|---|
| 2026-11-30 | **Aprovado pelo PO.** 15 critérios `Aceito`; S2-11 e S2-12 `Ressalva`. Decisões I-16 (roda do mouse rola a página em vez de mover o grafo) e I-18 (`run_once` não duplica um disparo no horário) aceitas. | S2-11: a permissão restrita da chave do cofre só é aplicada em Linux e macOS, e o teste dela ainda não rodou; no Windows vale a proteção da pasta do usuário. Fecha com o CI em Linux (D-7, D-18). S2-12: entrega de segredos ao executor Docker vai para a Sprint 1. Roteiro G2, passo 2: com cron "a cada minuto", `run_once` e `skip` criam o mesmo número de runs (I-18); a diferença aparece com `*/2` (ver Evidências). |
