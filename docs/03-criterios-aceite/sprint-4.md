# Critérios de aceite — Sprint 4: observabilidade, alertas, extensibilidade e semântica de `branch`/`wait`

| Campo | Valor |
|---|---|
| Status | Critérios `Aprovado` (Gate 3 em 2026-11-23); DoR `Aprovado` pelo PO em 2026-12-08; **gate da Sprint 4 aprovado com ressalva em 2026-12-08** |
| Versão | 1.0 |
| Data | 2026-11-22 |
| Tamanho | M |
| Blocos | B10, B13, B01, B09, B04 |

## Objetivo

O sistema conta o que acontece (métricas), avisa quando falha (alertas), aceita extensões (plugins) e executa `branch` e `wait` com semântica própria.

## Pré-condições (DoR da sprint)

- Sprints 2 e 3 aprovadas: ✔ Sprint 2 em 2026-11-30; Sprint 3 com ressalva em 2026-12-08.
- Lista fechada de itens de usabilidade vindos das retrospectivas das Sprints 0–3 (S4-12): ✔ [DoR-14](#lista-fechada-do-s4-12-dor-14).
- Decisões de DoR aprovadas pelo PO: ✔ [DoR-1 a DoR-15](#decisões-de-dor-aprovadas-pelo-po-2026-12-08), em 2026-12-08, com a Emenda 2 do ADR-0005 e a Emenda 1 do ADR-0004 (R2).
- Tamanho revisto na DoR: **G** (era M). A soma dos itens (tabela [R6](#tamanho-por-item-r6)) passa do que cabe numa sprint M.

## Itens herdados da Sprint 3 (gate de 2026-12-08)

| Origem | Item | Onde entra |
|---|---|---|
| Ressalva do S3-13 | Rodar `tests/e2e/test_builder_flow.py::test_three_blocks_end_to_end_with_load_in_docker` (extract → test → load no Docker pelo construtor) e o `check` completo com o Docker funcionando; corrigir o que aparecer | Início da sprint, assim que o Docker Desktop voltar a responder |

## Critérios

### Observabilidade e alertas (B10)

| ID | Bloco | Critério | Verificação | Status |
|---|---|---|---|---|
| S4-01 | B10 | Métricas por pipeline na API (`/pipelines/{id}/metrics`): taxa de sucesso, duração p50/p95 dos últimos N runs, runs na fila; página "Visão geral" na interface com essas métricas e os últimos runs com falha | `tests/integration/test_metrics.py`, `tests/e2e/test_overview.py` | Aceito |
| S4-02 | B10 | Entry point `pipeorc.alerts` com contrato `AlertChannel`; canais de fábrica **e-mail (SMTP)** e **webhook**; regra por pipeline "alertar em falha" (API, CLI, interface) | `tests/integration/test_alerts.py` (SMTP e HTTP falsos) | Aceito |
| S4-03 | B10 | Alerta contém pipeline, run, passo que falhou, trecho final do log e link para a interface; falha no envio do alerta é registrada e não afeta o run | `tests/integration/test_alert_content.py` | Aceito |

### Extensibilidade (B13)

| ID | Bloco | Critério | Verificação | Status |
|---|---|---|---|---|
| S4-04 | B13 | Carregamento por entry points nos quatro grupos (`action_types`, `executors`, `connectors`, `alerts`); plugin com erro na importação é isolado, registrado em `/info` e no `doctor`, e o servidor sobe | `tests/integration/test_plugins_loading.py` | Aceito |
| S4-05 | B13 | Contratos (`ActionType`, `Executor`, `Connector`, `AlertChannel`) publicados como `Protocol` com documentação e **teste de conformidade** reutilizável por autores de plugin | `tests/unit/plugins/test_contracts.py` | Aceito |
| S4-06 | B13 | Plugin de exemplo (pacote separado em `examples/plugin-exemplo/`) adiciona um tipo de ação com prefixo (`exemplo.sql`): aparece na paleta do construtor e como tag importável; executa; documentado passo a passo | `tests/integration/test_example_plugin.py` + Demo | Aceito |
| S4-07 | B13 | Plugin declara versão mínima do núcleo; versão incompatível é recusada com mensagem | `tests/unit/plugins/test_compat.py` | Aceito |

### Semântica de `branch` e `wait` (B01, B04)

| ID | Bloco | Critério | Verificação | Status |
|---|---|---|---|---|
| S4-08 | B01 | `branch`: o retorno do passo (nome ou lista de nomes de passos, ou booleano para dois ramos) define quais dependentes seguem; os demais ficam `SKIPPED` (e seus dependentes também); na interface os ramos pulados aparecem esmaecidos | `tests/integration/test_branch.py` + Demo | Aceito |
| S4-09 | B01 | `wait`: reexecução periódica (intervalo e timeout configuráveis pela tag) até o passo retornar verdadeiro; timeout → `FAILED`; cada verificação registrada sem criar tentativas infinitas no histórico | `tests/integration/test_wait.py` | Aceito |
| S4-10 | B04 | No construtor e no SDK, `branch` e `wait` perdem o aviso "semântica na Sprint 4" e ganham propriedades próprias | `tests/e2e/test_branch_wait_builder.py` | Aceito |

### Gatilhos (B09)

| ID | Bloco | Critério | Verificação | Status |
|---|---|---|---|---|
| S4-11 | B09 | Webhook de entrada (`POST /api/v1/hooks/{pipeline}/{token}`) dispara run com parâmetros do corpo; gatilho "ao concluir outra pipeline" (sucesso ou qualquer término) configurável por API/CLI/interface | `tests/integration/test_triggers.py` | Aceito |

### Refino

| ID | Bloco | Critério | Verificação | Status |
|---|---|---|---|---|
| S4-12 | B08 | Itens de usabilidade das retrospectivas das Sprints 0–3 (lista fechada na DoR) tratados ou explicitamente adiados com justificativa | Inspeção da lista | Aceito |

## Decisões de DoR aprovadas pelo PO (2026-12-08)

Cada uma responde uma pergunta que, se ficasse aberta, apareceria no meio da sprint (DoR §3). O PO aprovou todas como propostas em 2026-12-08. A última coluna mostra a alternativa descartada. Fatos de código citados: levantamento de 2026-12-08 no branch `sprint-3`.

### IR e semântica de `branch` e `wait` (S4-08 a S4-10)

| # | Decisão | Por quê | Alternativa descartada |
|---|---|---|---|
| DoR-1 | **Mudanças na IR são aditivas e ficam na v0.1** (Emenda 2 do ADR-0005). Há quatro mudanças: os campos opcionais `tasks[].wait` e `tasks[].branch`; `tasks[].type` passa a aceitar também `prefixo.nome` (tipo de plugin); e `executor.kind` passa a aceitar `prefixo.nome` (executor de plugin), com `executor.config`. **Campo novo vazio não entra no JSON canônico**, então o hash das pipelines já registradas não muda (teste dedicado) | Hoje o hash usa `model_dump` com todos os campos (`ir/canonical.py:13`). Um campo novo com padrão mudaria o hash de toda pipeline e criaria versão nova em todo registro. Nenhuma IR existente fica inválida, que é a regra da Emenda 1 | Subir para `ir_version` 0.2 com migrador: mais código e nenhum ganho, já que nada fica incompatível |
| DoR-2 | **Opções do `@wait`: `interval` e `max_wait`** (segundos), padrão 60 s e 3600 s. Na IR: `wait: {interval_s, max_wait_s}`, com `interval_s ≥ 1` e `max_wait_s ≥ interval_s`. O `timeout` continua sendo o limite de **cada** verificação, como nos outros tipos | Não troca o sentido de `timeout`, que já existe em todas as tags (`STEP_OPTIONS`) | Chaves reservadas dentro de `params`: misturaria configuração do orquestrador com os parâmetros da função |
| DoR-3 | **Cada verificação do `wait` roda a função de novo dentro da mesma tentativa** (mesma pasta `attempt-N`). O log de cada verificação ganha uma linha de cabeçalho ("— verificação 3 às 15:04 —"). O passo fica no estado novo **`WAITING`** ("aguardando condição"), e a API informa `checks` e `next_check_at`. Valor verdadeiro → `SUCCESS`; falso → nova verificação depois de `interval`. Exceção conta como falha de tentativa e usa os `retries`; o `max_wait` conta desde a primeira verificação e não reinicia. Passou do `max_wait` → `FAILED` ("a condição não foi atendida em 1 h; 60 verificações"). **A vaga de concorrência é liberada entre verificações**, e cancelar funciona durante a espera | Cumpre "sem tentativas infinitas no histórico": uma tentativa com N verificações. Liberar a vaga evita que um `wait` de 1 h segure um dos passos simultâneos (hoje o retry segura, `manager.py:456`) | Uma tentativa por verificação (simples, mas enche o histórico); reaproveitar `RETRY_WAIT` (confunde espera de condição com espera depois de erro) |
| DoR-4 | **Retorno do `branch`:** o nome de um passo, uma lista de nomes, `None` ou lista vazia (nenhum ramo segue), ou um booleano. Os nomes devolvidos têm de ser **dependentes diretos** do `branch` (por `inputs` ou `after`); nome fora disso → o `branch` falha com "o ramo 'x' não depende de 'decidir'". O booleano exige a configuração `@branch(on_true="carregar", on_false="avisar")` (nome ou lista), que vai para a IR como `branch: {on_true, on_false}`. O registro confere esses nomes. Booleano sem essa configuração → falha com mensagem | Os três formatos do critério, sem ambiguidade sobre qual ramo é o "verdadeiro" | Ramo do booleano pela ordem de declaração: frágil, porque mudar a ordem troca o ramo sem aviso |
| DoR-5 | **Ramos não escolhidos ficam `SKIPPED` com o motivo "ramo não escolhido por 'decidir'"**, e esse motivo se propaga aos descendentes. **Junção:** um passo com pelo menos uma dependência em `SUCCESS`, e as outras puladas por ramo, **roda**; as entradas que vêm do ramo pulado chegam como `None`. Se alguma dependência terminou em falha ou cancelamento, ou foi pulada por falha, o passo é pulado como hoje. **O run termina em `SUCCESS`** se nenhum passo falhou nem foi cancelado e todo `SKIPPED` veio de ramo. Na interface, o pulado por ramo aparece **esmaecido** e com o motivo ao passar o mouse; o pulado por falha continua como hoje | Hoje qualquer `SKIPPED` faz o run falhar (`manager.py:433`), então um `branch` sempre deixaria o run vermelho. O padrão "decidir → A ou B → finalizar" precisa da junção | Pular sempre a junção (padrão do Airflow): exigiria regra de disparo por passo, um conceito novo |
| DoR-6 | **Construtor e SDK (S4-10):** `branch` e `wait` perdem o aviso "semântica na Sprint 4". O `wait` ganha os campos "Intervalo (s)" e "Espera máxima (s)"; o `branch` ganha "Se verdadeiro" e "Se falso", que escolhem entre os blocos ligados à saída dele. Os modelos de código passam a mostrar o retorno esperado | Mesmas opções das tags (DoR-2, DoR-4), para manter a equivalência tags ≡ blocos | — |

### Plugins (S4-04 a S4-07)

| # | Decisão | Por quê | Alternativa descartada |
|---|---|---|---|
| DoR-7 | **Carga e compatibilidade.** Grupos `pipeorc.action_types`, `pipeorc.executors`, `pipeorc.connectors` e `pipeorc.alerts`, lidos na partida do servidor (instalou plugin → reinicia). Cada objeto carregado declara **`requires_pipeorc`** (especificador PEP 440, ex.: `">=0.5,<1"`), conferido com `packaging`, que passa a ser dependência explícita. Sem a declaração ou fora da faixa → **recusado** ("o plugin exemplo pede pipeorc >=0.6; este é 0.5.0"). Erro na importação → isolado, com estado "erro" e a última linha da exceção. Nomes de plugin levam prefixo (`prefixo.nome`); nome repetido → o segundo é recusado. `/info.plugins` vira lista de objetos (nome, grupo, pacote, versão, estado, mensagem); o `doctor` mostra uma linha por plugin. Instalação documentada: `pipx inject pipeorc <pacote>` | ADR-0012: o núcleo nunca importa o plugin direto, o plugin declara a versão mínima e uma falha não derruba o servidor. `ServerInfo.plugins` já existe e está vazio (`api/schemas.py:359`) | Ler só o `Requires-Dist` do pacote: o `pip` pode instalar com `--no-deps` e o servidor não teria como dar a mensagem |
| DoR-8 | **Tipo de ação de plugin.** O contrato `ActionType` (§11) tem `name`, `label`, `description`, `icon`, `color` e `code_template`, mais dois ganchos opcionais: `on_before_dispatch(attempt)`, no servidor, e **`on_result(valor, ctx)`**, no runner, que transforma o retorno da função antes de virar saída. **Tag:** `from pipeorc.tags import exemplo` e depois `@exemplo.sql`, um espaço de nomes por prefixo; na IR fica `type: "exemplo.sql"`. **Paleta:** a rota nova `GET /api/v1/action-types` lista os tipos do núcleo e dos plugins, e a interface deixa de ter a lista fixa (`web/src/api/types.ts:27`). O ícone vem de um conjunto fixo da interface; ícone desconhecido usa o do `step`. Registrar pipeline com tipo não instalado → 422 ("o tipo exemplo.sql não está instalado"); pipeline cujo plugin foi removido → o run não começa, com a mesma mensagem. No Docker, o plugin precisa estar na imagem; se faltar, a tentativa falha com mensagem | O ADR-0004 (regra 2) prevê tag importável, mas `pipeorc.tags.exemplo.sql` não cabe num nome Python com ponto; o espaço de nomes resolve isso sem colisão. Sem `on_result`, um tipo de plugin seria só um rótulo | Tag `exemplo_sql` (nome achatado): perde o prefixo e colide fácil |
| DoR-9 | **Plugin de exemplo em `exemplos/plugin-exemplo/`** (o repositório usa `exemplos/`; o critério dizia `examples/`). O tipo `exemplo.sql`: a função devolve um texto SQL, e o `on_result` executa esse SQL no arquivo SQLite indicado em `params.banco` e devolve as linhas (lista de dicionários). Conectores: o grupo é carregado e listado, e o SDK ganha `pipeorc.connect("nome", **config)` no runner; **nenhum conector de fábrica** no V1. Executor de plugin: entra no mesmo mapa de executores do servidor (hoje fixo em `server/main.py:66`) | Exemplo que roda sem nada externo (SQLite vem com o Python) e mostra o gancho de execução | Conector de fábrica (Postgres etc.): fora do escopo e candidato a plugin comercial (ADR-0012) |
| DoR-10 | **Teste de conformidade reutilizável:** o módulo público `pipeorc.plugins.testing` traz `check_action_type(obj)`, `check_executor(obj)`, `check_connector(obj)` e `check_alert_channel(obj)`, que autores de plugin chamam no próprio pytest. O plugin de exemplo usa esse módulo nos testes dele | Cumpre o "reutilizável por autores de plugin" do S4-05 | Só documentação do contrato |

### Alertas (S4-02, S4-03)

| # | Decisão | Por quê | Alternativa descartada |
|---|---|---|---|
| DoR-11 | **Canais e configuração.** Canais de fábrica: `email`, por SMTP com o `smtplib` da biblioteca padrão (sem dependência nova), e `webhook`, com `httpx`, que já é dependência. O servidor SMTP fica no `config.toml` em `[alerts.smtp]` (host, porta, usuário, remetente, `tls = "starttls" \| "ssl" \| "none"`), e a senha é **`${secret:nome}` do cofre**. **Regra por pipeline** (tabela `alert_rules`: pipeline, canal, destino, ligada): o destino é um endereço de e-mail ou uma URL, e a URL pode ser `${secret:nome}`, porque URLs de webhook costumam levar chave. A regra "alertar em falha" dispara quando o run termina em `FAILED`; cancelado não alerta. Pode haver várias regras por pipeline. Superfícies: API `GET/POST/DELETE /pipelines/{id}/alerts` e `POST /alerts/{id}:test`; CLI `pipeorc alerts add\|list\|remove\|test`; interface: seção "Alertas" no detalhe da pipeline | O servidor SMTP é da instalação e o destino é da pipeline. Senha e chave ficam no cofre, como os outros segredos (Sprint 2) | Servidor SMTP por regra: repete a mesma configuração em toda pipeline |
| DoR-12 | **Conteúdo e entrega.** O evento do alerta tem pipeline, versão, run, estado, o primeiro passo que falhou, o erro, o **trecho final do log** (últimas 40 linhas, até 4 KB, já com segredos mascarados), o início, o fim, a origem do disparo e o **link** para o run. O link usa a configuração nova `[server] public_url` (padrão `http://127.0.0.1:<porta>`). Assunto do e-mail: "[pipeorc] Falha em etl_vendas (run 3f2a…)". O webhook faz `POST` do evento em JSON, com limite de 10 s e 2 tentativas. A entrega acontece **depois** do fim do run, fora do caminho dele; cada envio fica registrado na tabela `alert_deliveries` (regra, run, enviado/falhou, erro, quando) e aparece na página do run. Falha no envio vai para esse registro e para o log do servidor, e não muda o run | Cumpre o S4-03 como está escrito. O link precisa de um endereço que quem recebe o alerta consiga abrir, e o servidor não sabe sozinho qual é | Só log do servidor para falhas de envio: invisível para quem usa a interface |

### Gatilhos (S4-11)

| # | Decisão | Por quê | Alternativa descartada |
|---|---|---|---|
| DoR-13 | **Webhook de entrada.** Tabela nova `triggers` (pipeline, tipo `webhook\|after_pipeline`, `token_hash`, pipeline de origem, `on = success\|any`, ligado). O token do webhook é `ph_` mais 32 bytes aleatórios; **só o SHA-256 é guardado**, e o valor aparece uma vez na criação, como nos tokens da API (`security.py:17-21`). A rota `POST /api/v1/hooks/{pipeline}/{token}` não usa Bearer: o token é a credencial. O corpo é um objeto JSON (pode vir vazio) com os parâmetros do run, validados como no `POST /runs` (422 com a lista dos aceitos), até 64 KB. Resposta 202 com `run_id`. Token inválido → 404, sem dizer se a pipeline existe. O token é **mascarado no log de acesso** do servidor. `Run.trigger = "webhook"`. Revogar = excluir o gatilho. **Ao concluir outra pipeline:** o tipo `after_pipeline` tem pipeline de origem e `on = success` (só sucesso) ou `any` (qualquer término, inclusive cancelado). Ele dispara no **fim do run, pelo engine**, pelo mesmo gancho dos alertas, e não pelo bus de eventos. O run novo usa os parâmetros padrão, tem `trigger = "pipeline"` e guarda a coluna nova `parent_run_id`, que a interface mostra como "disparado pelo run X". **Ciclo (A → B → A) é recusado na criação** (409, com o caminho). Superfícies: API `GET/POST/DELETE /pipelines/{id}/triggers`, CLI `pipeorc triggers add\|list\|remove`, seção "Gatilhos" no detalhe da pipeline. Migração 0003 | O bus é em memória e um assinante perde o evento se o servidor reiniciar (D-4). O fim do run no engine é o ponto que já grava o estado | Token em cabeçalho: o critério fixa o token no caminho. Disparo pelo bus: pode perder encadeamentos |

### Métricas e refino (S4-01, S4-12)

| # | Decisão | Por quê | Alternativa descartada |
|---|---|---|---|
| DoR-14 | **S4-12: lista fechada** na [tabela abaixo](#lista-fechada-do-s4-12-dor-14) | Pré-condição da sprint | — |
| DoR-15 | **Métricas.** `GET /pipelines/{id}/metrics?last=50` e `GET /metrics?last=50`, que traz todas as pipelines numa chamada; `last` vai de 1 a 500. Sobre os últimos N runs terminados: **taxa de sucesso** = sucesso ÷ (sucesso + falha), com cancelados contados à parte; **p50 e p95 da duração** (fim − início) dos runs com sucesso, pelo método do posto mais próximo; **na fila** = runs `PENDING`; **rodando** = `RUNNING`. O cálculo é feito em Python sobre uma consulta, sem tabela pré-calculada. **Página "Visão geral"** em `/overview`: é o primeiro item do menu e passa a ser o destino de `/`. Mostra uma tabela por pipeline (taxa, p50, p95, fila, último run) e os 10 últimos runs com falha de todas as pipelines, com link. O detalhe da pipeline ganha o mesmo quadro | Com o volume do V1 (milhares de runs), calcular na hora é rápido e não cria estado para manter. Uma rota para todas evita N chamadas na Visão geral | Tabela de métricas atualizada a cada run: mais rápida, mas é um estado a mais que pode divergir |

#### Lista fechada do S4-12 (DoR-14)

Débitos abertos nas retrospectivas das Sprints 0 a 3. "Tratar" quer dizer que o item entra na sprint com teste ou inspeção.

| Débito | O que é | Tratamento na Sprint 4 |
|---|---|---|
| D-24 | Pipeline chamada `new` não abre no construtor | **Tratar:** a pipeline nova passa a abrir em `/builder` (sem nome); `/builder/:ref` fica só para as existentes |
| D-25 | Caixas de escolha desligadas parecem ativas na visão somente leitura | **Tratar:** estilo de campo desligado no construtor (cor, cursor), com teste de navegador |
| D-26 | `prettier` fora das dependências e do `check` | **Tratar:** `prettier` fixo no `package.json`, `printWidth: 120`, etapa `--check` no `check` |
| D-27 | Token do servidor de teste aparece nas mensagens de erro dos testes | **Tratar:** o `ServerHandle` mascara o token na representação |
| D-10 | A API não diz quando será a próxima tentativa de um retry | **Tratar junto com o `wait`:** `next_attempt_at` em `RETRY_WAIT` (e `next_check_at` em `WAITING`, DoR-3); contagem regressiva na interface |
| D-2 | `pipeorc logs --follow` segue um passo por vez | **Tratar:** sem passo indicado, segue todos, com o nome do passo no início da linha |
| D-1 | Traceback no Windows com a saída da CLI em pipe fechado (`pipeorc runs \| more`) | **Tratar:** sair em silêncio no `BrokenPipeError` |
| D-14 | O engine não recebe relógio injetado | **Adiar** (Fase 2): os testes do `wait` usam intervalo de 1 s, o mínimo permitido, e a suíte segue no tempo atual |
| D-13 | Segredos e tokens só pela CLI e pela API | **Adiar** para a Sprint 5, como já proposto |
| D-15 | Fuso `local` e horário de verão | **Adiar** para a Sprint 5 (revisão já marcada) |
| D-7, D-18, D-19 | CI em nuvem, permissão da chave em Linux, lockfiles por plataforma | **Adiar** para a Sprint 5: dependem do ambiente de produção (pendência A-4), que define em que sistema o CI tem de rodar |
| D-5 | Entradas grandes entre passos passam por `inputs.json` | **Adiar** para a Sprint 5 (documentação de boas práticas, como planejado) |
| D-4 | Bus em memória perde o replay no reinício | **Adiar** para a Fase 2 (worker separado). A DoR-13 tira os gatilhos do bus para não depender dele |
| D-12, D-20, D-21 | Agendamento no navegador, imagens no Docker, `doctor` sem Docker | Aceitos como estão em gates anteriores; nada a fazer |
| D-23 | Variante Docker do S3-13 | Item herdado (seção acima), não usabilidade |

### Contratos escritos antes do código (R3)

- **IR:** Emenda 2 do ADR-0005 (DoR-1, DoR-2, DoR-4); `GET /ir/schema` passa a refletir os campos novos.
- **Estados:** `TaskState.WAITING`; o motivo do `SKIPPED` passa a distinguir ramo e falha (DoR-5).
- **Banco (migração 0003):** tabelas `alert_rules`, `alert_deliveries` e `triggers`; colunas `runs.parent_run_id` e `attempts.checks`; novos valores de `runs.trigger` (`webhook`, `pipeline`).
- **API:** `GET /action-types`; `GET /metrics`, `GET /pipelines/{id}/metrics`; `GET/POST/DELETE /pipelines/{id}/alerts`, `POST /alerts/{id}:test`; `GET/POST/DELETE /pipelines/{id}/triggers`; `POST /hooks/{pipeline}/{token}`; `/info.plugins` como lista de objetos; `next_attempt_at`, `next_check_at` e `checks` no passo.
- **Plugins:** os quatro `Protocol` da arquitetura §11 com os campos da DoR-7 e DoR-8 (`requires_pipeorc`, `description`, `color`, `on_result`), publicados em `pipeorc.plugins`, mais `pipeorc.plugins.testing`.
- **Configuração:** `[alerts.smtp]` e `[server] public_url`.
- **CLI:** `pipeorc alerts …`, `pipeorc triggers …`; `pipeorc logs --follow` sem passo (D-2).

### Dados de teste e ambiente (R4, R5)

- SMTP falso: `aiosmtpd` como dependência de desenvolvimento, usado nos testes e como receptor na demonstração. Webhook falso: servidor HTTP local dentro do teste.
- Plugin nos testes: o exemplo é instalado com `pip install --target` numa pasta temporária, que entra no `PYTHONPATH` do servidor de teste. Nada é instalado no `.venv`.
- Fixtures de pipeline: `tests/fixtures/sprint4/` com `branch_nome.py`, `branch_booleano.py`, `branch_juncao.py`, `wait_arquivo.py` e `encadeada.py`.
- Docker: só o item herdado precisa dele. O Docker Desktop continua travado nesta máquina (risco; ver a seção de itens herdados).

### Tamanho por item (R6)

| Item | Tamanho |
|---|---|
| S4-01 métricas + Visão geral | M |
| S4-02 / S4-03 alertas | M |
| S4-04 / S4-05 / S4-07 carga, contratos, compatibilidade | M |
| S4-06 plugin de exemplo (tag, paleta, `on_result`) | M |
| S4-08 `branch` + junção | M |
| S4-09 `wait` (estado novo, vaga liberada) | M |
| S4-10 propriedades no construtor | P |
| S4-11 webhook + encadeamento | M |
| S4-12 lista fechada (7 itens a tratar) | M |

## Fora do escopo

Marketplace de plugins, SSO, métricas exportadas para sistemas externos (Futuro).

## Roteiro de demonstração do gate (G4)

1. Visão geral com métricas após uma série de runs com sucessos e falhas.
2. Pipeline com falha disparando alerta por webhook (receptor local) e por e-mail (servidor SMTP local).
3. Instalar o plugin de exemplo; ver o tipo novo na paleta; usar como tag num arquivo; executar.
4. Pipeline com `branch` escolhendo um ramo e pulando o outro; pipeline com `wait` esperando um arquivo aparecer.
5. Disparar um run por webhook com `curl`.

## Registro do gate

| Data | Decisão | Ressalvas |
|---|---|---|
| 2026-12-08 | **Aprovado com ressalva** pelo PO, depois da demonstração do roteiro G4 e das correções que ela pediu (C-30 a C-34): S4-01 a S4-12 `Aceito`; itens herdados D-1, D-2, D-10, D-24, D-25, D-26 e D-27 atendidos | D-23 (variante Docker do S3-13, `tests/e2e/test_builder_flow.py`) segue sem rodar: o Docker Desktop desta máquina não responde. Vai como item herdado da Sprint 5. A proposta P-3 (reiniciar o Docker Desktop) fica para o PO |
