# Sprint 4 — Nota de implementação

| Campo | Valor |
|---|---|
| Status | `Aprovado` — gate da Sprint 4 em 2026-12-08, com ressalva (D-23: variante Docker do S3-13) |
| Período | 2026-12-08 |
| Branch | `sprint-4` (a partir de `sprint-3`) |
| Critérios | [sprint-4.md](../03-criterios-aceite/sprint-4.md) (S4-01 a S4-12) |
| DoR | Aprovado pelo PO em 2026-12-08 (DoR-1 a DoR-15, Emenda 2 do ADR-0005, Emenda 1 do ADR-0004) |

## 1. O que foi construído

**IR e SDK (Emenda 2 do ADR-0005, Emenda 1 do ADR-0004):**
- A IR continua `0.1`. Os campos novos `wait` (`interval_s`, `max_wait_s`) e `branch` (`on_true`, `on_false`) são opcionais e só aparecem quando configurados: a forma canônica e o hash das pipelines antigas não mudam (teste de regressão com o hash medido antes da sprint).
- Tipos de ação e executores de plugin com prefixo (`exemplo.sql`), no padrão `prefixo.nome`.
- Tags `@wait(interval=, max_wait=)` e `@branch(on_true=, on_false=)`, com mensagens em pt-BR para opção inválida.
- `pipeorc.tags`: as tags do núcleo e um espaço de nomes por prefixo de plugin (`from pipeorc.tags import exemplo` e depois `@exemplo.sql`). Prefixo sem plugin instalado explica como instalar.
- `pipeorc.connect("nome", **config)` para conectores de plugin dentro do passo.

**Motor (S4-08, S4-09, D-10):**
- `branch`: o retorno (nome, lista, `None` ou booleano com `on_true`/`on_false`) escolhe os dependentes diretos que seguem; os outros ficam `SKIPPED` com "ramo não escolhido por 'decidir'", e isso se propaga. Junção: roda com `None` no lugar da entrada pulada. O run termina em `SUCCESS` quando todo `SKIPPED` veio de ramo.
- `wait`: a função roda a cada intervalo dentro de **uma** tentativa até devolver verdadeiro; cada verificação fica no log ("— verificação N às HH:MM:SS —") e na contagem da tentativa (`checks`). Estourar a espera máxima falha sem novas tentativas. Entre verificações o passo fica `WAITING` e **libera a vaga** de concorrência.
- `next_check_at` em `WAITING` e `next_attempt_at` em `RETRY_WAIT` (D-10).
- Ganchos de fim de run (`run_end_hooks`), usados pelos alertas e pelos gatilhos, chamados em todos os caminhos de término.

**Plugins (S4-04 a S4-07):**
- Carga por entry points nos grupos `pipeorc.action_types`, `pipeorc.executors`, `pipeorc.connectors` e `pipeorc.alerts`. Plugin com erro, versão incompatível, nome do núcleo ou contrato incompleto fica de fora, aparece em `/info` e no `doctor` com o motivo, e o servidor sobe.
- Contratos como `Protocol` em `pipeorc.plugins` e o teste de conformidade `pipeorc.plugins.testing` (`check_action_type`, `check_executor`, `check_connector`, `check_alert_channel`).
- `GET /api/v1/action-types` para a paleta do construtor. Registrar pipeline com tipo ou executor não instalado responde 422.
- Plugin de exemplo em `exemplos/plugin-exemplo/` (tipo `exemplo.sql`, que roda SQL num SQLite pelo gancho `on_result`), com testes próprios e guia passo a passo.

**Alertas (S4-02, S4-03):**
- Canais `email` (SMTP com `smtplib`) e `webhook` (`httpx`, 10 s, 2 tentativas). Regra por pipeline com destino em texto ou `${secret:nome}`.
- O alerta sai depois do fim do run com falha, fora do caminho do run, e traz pipeline, versão, run, passo que falhou, erro, últimas 40 linhas do log (até 4 KB, com segredos mascarados), horários, origem e link (`[server] public_url`). Cada envio fica registrado (`GET /runs/{id}/alerts`); falha no envio não muda o run.
- `POST /api/v1/alerts/{id}:test` envia um alerta de teste.

**Gatilhos (S4-11):**
- Webhook de entrada `POST /api/v1/hooks/{pipeline}/{token}`: sem Bearer, token `ph_…` mostrado só na criação (guardado como SHA-256), corpo JSON com os parâmetros (até 64 KB), 202 com `run_id`. O token sai mascarado (`ph_***`) nos logs do servidor.
- "Ao concluir outra pipeline" com `on = success | any`; o run disparado guarda `parent_run_id` e `trigger = "pipeline"`. Ciclo e gatilho repetido respondem 409; excluir uma pipeline leva junto os gatilhos dela e os que esperavam por ela.

**Métricas (S4-01):** `GET /api/v1/pipelines/{ref}/metrics?last=50` e `GET /api/v1/metrics?last=50`, calculadas na hora sobre os últimos N runs terminados (taxa = sucesso ÷ (sucesso + falha), p50/p95 pelo posto mais próximo só dos runs com sucesso, fila e rodando) e as 10 últimas falhas.

**Banco:** migração `0003` com `alert_rules`, `alert_deliveries`, `triggers`, `runs.parent_run_id`, `task_runs.branch_skipped`, `task_runs.next_at` e `attempts.checks`.

**CLI:** `pipeorc alerts list|channels|add|rm|test`, `pipeorc triggers list|add|rm` (`--webhook` ou `--after <pipeline> [--on any]`), `pipeorc logs <run> --follow` sem passo segue todos (D-2), saída em pipe fechado sem traceback (D-1).

**Interface:**
- Página **Visão geral** (`/overview`), primeiro item do menu e destino de `/`: tabela por pipeline (taxa, p50, p95, fila, último run) e os 10 últimos runs com falha, com link; atualiza sozinha a cada run.
- Detalhe da pipeline: quadros **Métricas**, **Alertas** (adicionar, testar, remover) e **Gatilhos** (novo webhook com a URL mostrada uma vez, "Rodar ao concluir" outra pipeline).
- Detalhe do run: estado "Aguardando condição", contagem regressiva da próxima verificação ou tentativa, verificações feitas, passo pulado por ramo esmaecido com o motivo na dica, alertas enviados e "outra pipeline: run X" com link.
- Construtor: paleta vinda do servidor, com os tipos de plugin (rótulo, cor, ícone e modelo de código do plugin); `branch` e `wait` sem o aviso da Sprint 4 e com propriedades próprias (Intervalo (s), Espera máxima (s); Se verdadeiro, Se falso); executor de plugin preservado; bloco pulado por ramo esmaecido no desenho.
- Pipeline nova em `/builder` (D-24); campo desligado com cor e cursor de desligado (D-25); `prettier` no `check` (D-26).

**Pipelines de referência:** `tests/fixtures/sprint4/` com `branch_nome`, `branch_booleano`, `branch_juncao`, `wait_arquivo` e `encadeada`, escritas com tags. As quatro primeiras são montadas também bloco a bloco e dão a mesma IR; todas rodam de ponta a ponta nos testes.

## 2. Decisões tomadas durante a implementação

| # | Decisão | Motivo | Contrato afetado |
|---|---|---|---|
| I-45 | **Sem a dependência `packaging`:** a faixa `requires_pipeorc` é conferida por um subconjunto do PEP 440 próprio (`pipeorc/plugins/versions.py`, só biblioteca padrão: `>=`, `>`, `<=`, `<`, `==` com `.*`, `!=`, `~=`; pré-lançamentos contam como a versão final) | Acrescentar a dependência exigiria regenerar o lockfile pela rede; o subconjunto cobre o que um plugin declara | Nenhum |
| I-46 | **SMTP falso próprio em vez do `aiosmtpd`** (a seção R4 previa o `aiosmtpd`): `scripts/smtp_local.py`, com a biblioteca padrão, usado nos testes e na demonstração (`python scripts/smtp_local.py --port 2525`) | Mesmo motivo do I-45; o receptor só precisa aceitar e guardar mensagens | Nenhum |
| I-47 | Versão do pacote passa a `0.5.0` já durante a sprint (`pyproject.toml`, `pipeorc/__init__.py`, `web/package.json`) | O plugin de exemplo declara `>=0.5,<1`; com `0.4.0` ele seria recusado | Nenhum |
| I-48 | `GET /action-types` devolve os tipos do núcleo só com o nome; os de plugin vêm com rótulo, descrição, ícone, cor e modelo | A interface já tem os textos e ícones do núcleo em pt-BR | Nenhum |
| I-49 | O modelo de código de um tipo de plugin usa `{nome}` no lugar do nome do bloco | O nome do bloco é o nome da função (DoR-2 da Sprint 3) | Contrato `ActionType.code_template` |
| I-50 | Ícones de plugin por nome, num conjunto fixo da interface: `database`, `mail`, `clock`, `globe`, `file`, `code`, `cloud` e os nomes dos tipos do núcleo; nome desconhecido usa o do `step` | DoR-8 (conjunto fixo) | Nenhum |
| I-51 | No construtor, preencher um dos campos do `wait` grava os dois (o vazio fica com o padrão, 60 s ou 3600 s); os dois vazios não gravam `wait` | É o que as tags fazem; mantém tags ≡ blocos | Nenhum |
| I-52 | No `branch`, um bloco fica em um ramo só: marcar "Se verdadeiro" desmarca "Se falso" do mesmo bloco; só os dependentes diretos aparecem | O registro recusa os outros casos; a tela não deixa montar | Nenhum |
| I-53 | O comando `pipeorc` passa a apontar para `pipeorc.cli.main:main` (antes `:app`) | O tratamento do pipe fechado (D-1) precisa envolver a execução. Instalações existentes precisam reinstalar o pacote (a operação **Atualizar** já reinstala) | Ponto de entrada do pacote |
| I-54 | No Windows, o pipe fechado chega como `OSError [Errno 22]`, não `BrokenPipeError`; a CLI só sai em silêncio quando o erro nasceu escrevendo na saída redirecionada | Sem isso o D-1 não valeria no Windows; outro erro com o mesmo código continua aparecendo | Nenhum |
| I-55 | `logs --follow` sem passo segue cada tentativa pelo fluxo próprio dela (o servidor manda o que já existe e depois o que chega), em paralelo, e descobre tentativas novas pelos eventos do run | Pelo fluxo geral de eventos não dava para emendar o log já escrito com o novo sem perder ou repetir linhas | Nenhum |
| I-56 | A URL do webhook na interface é montada no navegador com o endereço da página; na CLI, com o endereço do servidor usado | O token só existe na resposta de criação | Nenhum |
| I-57 | `prettier` com `endOfLine: "auto"` | O repositório usa `core.autocrlf`; sem isso, todo arquivo daria diferença | Nenhum |

## 3. Defeitos corrigidos de passagem

| # | Defeito | Correção |
|---|---|---|
| C-25 | Dependente direto **não escolhido** pelo `branch` rodava quando também recebia dados de outro passo (a regra de junção valia para ele). Achado pela fixture `branch_juncao` | Dependente direto não escolhido é pulado por ramo, com ou sem outras entradas; a junção vale só para quem recebe de um ramo já pulado |
| C-26 | `/info` respondia 500 quando a saúde de um executor de plugin falhava | O executor aparece com estado "desconhecido" e a mensagem |
| C-27 | Plugin com nome do núcleo (ex.: canal `email`) era recusado como "contrato incompleto" | A conferência do nome reservado vem antes da do contrato, com a mensagem certa |
| C-28 | `from pipeorc.tags import exemplo` sem o plugin mostrava só "cannot import name" | O módulo levanta `ImportError` com a explicação de como instalar |
| C-29 | Todo passo ficou ~0,1 s mais lento para começar: o pacote passou a importar `importlib.metadata` (para os plugins) na partida do runner. Notado ao investigar o teste de paralelismo do engine, que passou de 6 s numa rodada do `check` (10,4 s; a carga da máquina explica a maior parte, e sozinho o teste passa) | A importação acontece só quando um tipo ou conector de plugin é usado. O teste deixou de medir o tempo total do run, que com a cobertura medindo os subprocessos vai de 2,6 s a 12 s conforme a carga da máquina, e passou a medir a demora de despacho entre um passo e o seguinte (abaixo de 1 s nas medições) |
| C-30 | O erro de um passo (na tabela de passos e no alerta) era só "a tarefa terminou com código de saída 1"; a exceção real ficava no fim do log. Achado na demonstração G4 | O runner grava a última linha da exceção (`Tipo: mensagem`, até 500 caracteres) em `error.txt`; o servidor a usa como erro, com os segredos mascarados, e apaga o arquivo. `sys.exit(n)` vira "a tarefa chamou sys.exit(n)". Sem o arquivo, continua o código de saída |
| C-31 | Linhas de log que chegam ao vivo (interface e `pipeorc logs --follow`) vinham sem a hora no começo; só as já gravadas no arquivo a tinham. Apareceu no log do `wait` na demonstração | A interface e a CLI montam a linha com a hora do evento, na mesma forma do `log.txt` |
| C-32 | Parâmetro longo (caminho) alargava o quadro "Parâmetros" do run e a página. Achado na demonstração | O valor quebra dentro do quadro; o nome do parâmetro não quebra |
| C-33 | "ramo não escolhido por 'decidir'" aparecia em vermelho, como erro. Achado na demonstração | Em cinza na linha pulada por ramo |
| C-34 | O receptor SMTP de teste (`scripts/smtp_local.py`) dava erro ao encerrar a conexão (acento numa resposta ASCII). Achado na demonstração | Resposta só em ASCII |

## 4. Itens herdados

| Item | Situação |
|---|---|
| D-1, D-2 | Feitos (I-53 a I-55) |
| D-10 | Feito junto com o `wait` |
| D-24, D-25, D-26 | Feitos |
| D-27 | Feito (`ServerHandle` não mostra o token na representação) |
| Variante Docker do S3-13 | **Não rodou:** o Docker Desktop continua sem responder nesta máquina (`docker version` estoura o tempo). O teste está pronto e marcado `docker` |

## 5. Dependências novas

| Pacote | Versão | Uso |
|---|---|---|
| `prettier` (interface, desenvolvimento) | 3.10.2 (fixa) | Formatação da interface no `check` (D-26) |

Nenhuma dependência Python nova (I-45, I-46).

## 6. Limitações conhecidas

- O construtor não edita executores de plugin: mostra e preserva o que veio do código.
- Token de webhook perdido não se recupera: remova o gatilho e crie outro.
- Métricas são calculadas a cada consulta sobre os últimos 50 runs terminados por pipeline (DoR-15); a Visão geral faz uma consulta por pipeline.
- Encadeamento só pela API, CLI e interface; não há tag no código (DoR-13).
- A variante Docker do S3-13 continua pendente (seção 4).
