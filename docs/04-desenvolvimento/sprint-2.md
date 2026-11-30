# Sprint 2 — Nota de implementação

| Campo | Valor |
|---|---|
| Status | `Aprovado` — gate da Sprint 2 em 2026-11-30 |
| Período | 2026-11-25 a 2026-11-30 |
| Branch | `sprint-2` (a partir de `sprint-0`) |
| Critérios | [sprint-2.md](../03-criterios-aceite/sprint-2.md) (S2-01 a S2-17) |
| Ordem | Antecipada antes da Sprint 1 por decisão do PO (Docker ainda ausente) |

## 1. O que foi construído

```
pipeorc/
  config.py                       novos campos: run_timeout_s, retry_backoff_*, scheduler.tick_s, [retention]
  sdk/secrets.py                  secret("NOME") — referência a segredo no código (só biblioteca padrão)
  runner/run.py                   troca o marcador {"$secret": NOME} pela variável PIPEORC_SECRET_NOME
  server/
    engine/manager.py             admissão por pipeline, cancelamento, tempo limite do run, backoff configurável,
                                  segredos no despacho, mascaramento de logs, encerramento que mata as tentativas
    engine/params.py              resolução de ${param:} e ${secret:}; mascaramento
    scheduler/cron.py, loop.py    cron com fuso; tique com relógio injetável; políticas de perdidos e sobreposição
    services/schedules.py         criar, editar, sincronizar com o schedule= da definição, prévia
    services/retention.py         poda de runs e diretórios
    secrets/vault.py              Fernet; chave em <dados>/secret.key
    api/v1/schedules.py, secrets.py, tokens.py   rotas novas; runs.py ganhou :cancel, :prune, since/until
    storage/alembic/versions/0002_*              schedules, secrets, pipelines.max_parallel_runs
  cli/main.py, local_ops.py       runs (lista, cancel, prune), schedules, secrets, token (+ reset local), configure
web/                              ver seção 5
```

## 2. Decisões tomadas durante a implementação

| # | Decisão | Motivo | Contrato afetado |
|---|---|---|---|
| I-1 | **S2-02:** `schedule=` na tag `@pipeline` cria o agendamento **habilitado** (origem "definição"). Nova versão com outro cron atualiza o cron sem mudar o habilitado/desabilitado que a pessoa escolheu; versão sem `schedule=` desabilita. Agendamentos manuais nunca são tocados pelo registro | Quem escreveu o cron no código quis agendar; a escolha manual da pessoa prevalece depois | API: `RegisterResult.schedule` (aditivo) |
| I-2 | Limite de runs simultâneos **por pipeline** fica no servidor (`Pipeline.max_parallel_runs`, padrão 1), não na IR; ajustável por `PATCH /pipelines/{ref}` e `pipeorc configure` | É configuração de operação, não definição; não muda o hash da versão | API aditiva; banco (migração 0002) |
| I-3 | Runs manuais acima do limite **esperam na fila**; disparos agendados seguem `overlap_policy` (`skip` padrão, com evento, ou `queue`); runs de recuperação de disparos perdidos sempre entram na fila | Uma pessoa que clica "Executar" espera que rode; um cron que encavala não deve acumular sem querer | Nenhum |
| I-4 | Disparo "no horário" = até `max(60 s, 2 tiques)` de atraso; mais que isso é "perdido" e segue `missed_policy` | Cobre o atraso normal do tique sem confundir com máquina desligada | Nenhum |
| I-5 | Reabilitar um agendamento conta a partir de agora; o período desabilitado não é recuperado | Desabilitar é decisão explícita | Nenhum |
| I-6 | Segredo em parâmetro vira o marcador `{"$secret": "NOME"}` no `task.json`; o valor viaja só pela variável `PIPEORC_SECRET_NOME`; no `env` do executor Docker a referência pode estar no meio do texto | Critério S2-12: o valor nunca em arquivo, IR ou resposta da API | Protocolo do runner (aditivo, ADR-0009) |
| I-7 | `secret("NOME")` no SDK: no registro vira `${secret:NOME}`; em modo de desenvolvimento lê a variável `NOME` ou `PIPEORC_SECRET_NOME` | Usuário não precisa escrever a sintaxe `${...}` (simplicidade pedida pelo PO) | SDK: função pública nova |
| I-8 | Mascaramento troca por `***` valores com 4 caracteres ou mais | Mascarar valores curtíssimos destruiria logs legítimos | Nenhum |
| I-9 | Run que referencia segredo inexistente termina `FAILED` antes de começar; as tarefas ficam `SKIPPED` com a mensagem nomeando o segredo | Critério S2-14 | Nenhum |
| I-10 | Tempo limite do run (`[limits] run_timeout_s`): tentativas em andamento terminam `FAILED` com o motivo; tarefas que não começaram ficam `SKIPPED`; o que já terminou continua como estava | Critério S2-07 | Configuração nova |
| I-11 | Encerramento do servidor mata os processos das tentativas e registra o run como `FAILED` ("o servidor foi encerrado durante o run"); numa queda, a próxima partida marca `FAILED` ("reiniciado"); runs `PENDING` são reenviados na partida | Evita processos órfãos e runs presos | Nenhum |
| I-12 | `pipeorc token reset` gera token novo para a CLI direto no diretório de dados; `pipeorc init` não recria um token revogado | Revogar o token em uso não pode trancar o dono da máquina | CLI nova |
| I-13 | Retenção automática a cada hora quando `[retention]` está configurada, além de `pipeorc runs prune` / `POST /runs:prune`; runs ativos nunca são podados | Critério S2-17 | Configuração nova |
| I-14 | Filtro de período aceita data ou data-hora ISO; sem fuso, vale o horário local do servidor; `until` é exclusivo | Datas digitadas por pessoas são locais | API aditiva |
| I-15 | Relógio injetável só no agendador; o engine usa o tempo real com durações curtas nos testes (backoff de 0,2 s) | O DoR pedia relógio no engine também; o tempo real se mostrou suficiente e mais fiel para timeouts e processos | Nenhum |
| I-16 | **Muda um comportamento da Sprint 0:** a roda do mouse sobre o grafo agora rola a página. Antes ela movia o grafo (`panOnScroll`). Mover o grafo continua por arraste; o zoom, pelos botões + e − | Na inspeção visual, o grafo (520 px de altura) ocupava quase toda a tela: a página não rolava e os cartões saíam de vista | Nenhum (só interface). Aceita pelo PO no gate de 2026-11-30 |
| I-18 | `run_once`: se, ao religar, houver também um disparo **no horário** (I-4), ele já é o run único, e nenhum run de recuperação extra é criado. O evento `schedule.missed` informa `recovered: 0`. Sem disparo no horário, cria 1 run de recuperação | Dois runs seguidos da mesma pipeline no mesmo instante fariam o mesmo trabalho duas vezes. Consequência: com cron de minuto em minuto sempre há um disparo no horário ao religar, e `run_once` e `skip` criam o mesmo número de runs | Nenhum. Aceita pelo PO no gate de 2026-11-30 |
| I-17 | "Duração" de um run conta a partir do início da execução; um run que nunca começou (cancelado na fila, ou ainda pendente) mostra "—" | Antes mostrava o tempo na fila como se fosse execução | Nenhum (só interface) |

## 3. Defeitos corrigidos de passagem

| # | Defeito | Correção |
|---|---|---|
| C-1 | Com `keep_failed_workdirs = false`, o engine apagava os artefatos de uma tarefa **bem-sucedida**, e a tarefa seguinte perdia a entrada | Lógica removida; a limpeza de diretórios passa a ser só a retenção |
| C-2 | `pipeorc init` tentaria recriar um token revogado e quebraria na restrição de unicidade | Só recria se o hash não existe |
| C-3 | Criar agendamento fora da coleção carregada da pipeline podia duplicar o agendamento da definição numa mesma sessão | O agendamento é anexado à coleção |
| C-4 | O runner usava `setdefault` para `PIPEORC_WORKDIR`, `PIPEORC_TASK_ID` e `PIPEORC_ARTIFACTS`: um valor herdado do ambiente do servidor apontava a tarefa para outra tentativa | O runner sempre sobrescreve; teste de regressão no executor Local |
| C-5 | `GET /events?pipeline=` aceitava só o id; a interface trabalha com o nome | Aceita nome ou id; pipeline desconhecida → 404 |

Os defeitos achados pelos testes e pela inspeção visual no fim da sprint estão no [relatório de testes](../05-testes/sprint-2.md), seção 5.

## 4. Dependências novas

| Pacote | Versão | Uso |
|---|---|---|
| cryptography | 50.0.2 | Fernet no cofre (previsto na arquitetura §2) |
| croniter | 7.0.0 | Cálculo de cron (previsto no ADR-0010) |
| tzdata | 2026.6 | Base de fusos para o `zoneinfo` no Windows |

`requirements-dev.lock` regenerado.

## 5. Interface web

A interface foi construída depois que as rotas da API estavam prontas e testadas. Nenhuma rota precisou mudar por causa dela, exceto o filtro de eventos por nome (C-5).

| Tela | O que ganhou | Critério |
|---|---|---|
| Lista de pipelines | Coluna "Agendamento": próximo disparo no horário local ("hoje às 15:55") e o cron | S2-01 |
| Detalhe da pipeline: resumo | Próximo disparo com contagem ("em 1 min"), número de agendamentos ativos, campo "Runs simultâneos" (salva por `PATCH /pipelines/{ref}`) | S2-01, S2-05 |
| Detalhe da pipeline: cartão "Agendamentos" | Um item por agendamento: cron, origem ("código" ou "manual"), fuso, próximos 3 disparos, políticas, último disparo, contagem de pulados; chave Habilitado; Editar; Excluir com confirmação. Agendamento vindo do código explica o que um novo registro sobrescreve | S2-01, S2-02 |
| Formulário de agendamento | Atalhos (a cada minuto, a cada 5 min, de hora em hora, todo dia às 06:00, dias úteis às 08:00); fusos do Brasil, outros comuns e nome IANA livre; as duas políticas com explicação que muda com a escolha; prévia ao vivo dos próximos disparos (`/schedules:preview`, com espera de digitação); erro de cron em pt-BR vindo da API bloqueia o envio | S2-01, S2-04, S2-05 |
| Detalhe do run | Botão "Cancelar" com diálogo de confirmação (texto diferente para run na fila e em execução); aviso "Motivo" para run cancelado; estado "Aguardando nova tentativa" na tabela de passos e no visualizador de logs | S2-06, S2-08 |
| Visualizador de logs | Uma etiqueta por tentativa (número, estado, duração); a mais recente vem selecionada; clicar mostra o log daquela tentativa | S2-06, S2-16 |
| Lista de runs | Filtro de período "De" e "Até" (datas locais; o dia escolhido entra inteiro), guardado na URL, com "Limpar período"; aviso quando "de" é depois de "até" | S2-16 |
| Atualização ao vivo | `useLiveRefresh`: escuta `/events` e agrupa rajadas de eventos numa única atualização; a consulta periódica continua como reserva | — |

Arquivos novos: `api/useLiveRefresh.ts`; `components/CancelRunButton.tsx`, `ConfirmDialog.tsx`, `MaxParallelRunsEditor.tsx`, `ScheduleForm.tsx`, `SchedulesCard.tsx`; `utils/attempts.ts`, `period.ts`, `schedule.ts`, `useDebouncedValue.ts`. Testes da interface: 4 arquivos novos no vitest (tentativas, runs simultâneos, período, agendamento) e 3 arquivos novos de ponta a ponta (`tests/e2e/test_schedules.py`, `test_history.py`, `test_cancel.py`).

Segredos e tokens ficam só na CLI e na API nesta sprint (os critérios não pedem tela); proposta registrada como débito D-13.
