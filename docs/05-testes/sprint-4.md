# Sprint 4 — Relatório de testes

| Campo | Valor |
|---|---|
| Status | `Aprovado` — gate da Sprint 4 em 2026-12-08, com ressalva (D-23: variante Docker do S3-13) |
| Data da execução | 2026-12-08 |
| Ambiente | Windows 11, Python 3.13 (`.venv`), Node 24, Microsoft Edge via Playwright (`--browser-channel msedge`); Docker Desktop **sem responder**, testes Docker desligados (`PIPEORC_TEST_DOCKER=off`) |
| Comando | `scripts/check.sh` → código 0, "TUDO VERDE" (terceira rodada e de novo depois das correções da demonstração); pytest em 613 s |
| Versão | 0.5.0 |

## 1. Resultado por etapa do `check`

| Etapa | Resultado |
|---|---|
| ruff (formatação e lint) | 229 arquivos formatados; nenhum problema |
| mypy | sem erros em 94 arquivos |
| prettier (novo, D-26) | todos os arquivos da interface no formato |
| tsc (interface) | sem erros |
| vitest (interface) | 14 arquivos, **125 testes**, todos passaram (eram 114) |
| build da interface | JS principal 354 kB (107 kB gzip; era 334 kB); construtor em pedaço separado de 56 kB; editor Monaco 2.847 kB (736 kB gzip), baixado só no construtor |
| pytest | **509 testes: 475 passaram, 34 pulados** (33 pedem Docker; 1 só vale fora do Windows) |
| pisos de cobertura (DoD D3) | todos atendidos; **92 %** no total (92,5 %) |

## 2. Testes Python por tipo

| Tipo | Arquivos | Testes | O que a sprint acrescentou |
|---|---|---|---|
| Unitários | 25 | 221 | IR com `wait`/`branch` e hash de referência, tags `@wait`/`@branch` e espaço de nomes de plugin, compatibilidade de versão e contratos de plugin |
| Integração (servidor real em uvicorn) | 34 | 174 | Métricas, alertas (SMTP e HTTP falsos), plugins, `branch`, `wait`, gatilhos, CLI de alertas e gatilhos, D-1, D-2 e as pipelines de referência |
| Equivalência tags ≡ blocos | 2 | 6 | — (a equivalência das pipelines da Sprint 4 está em `test_sprint4_fixtures.py`) |
| Docker (`tests/docker`) | 11 | 25 | — (todos pulados nesta execução) |
| Ponta a ponta (Playwright) | 25 | 83 | Visão geral, quadros de alertas e gatilhos, propriedades de `wait`/`branch` no construtor e estados novos na página do run |

### Testes por critério

| Critério | Arquivo | Testes | Resultado |
|---|---|---|---|
| S4-01 | `tests/integration/test_metrics.py`, `tests/e2e/test_overview.py` | 3 + 2 | passaram |
| S4-02 | `tests/integration/test_alerts.py`, `tests/e2e/test_alerts_triggers_ui.py` | 5 + 1 | passaram |
| S4-03 | `tests/integration/test_alert_content.py` | 3 | passaram |
| S4-04 | `tests/integration/test_plugins_loading.py` | 3 | passaram |
| S4-05 | `tests/unit/plugins/test_contracts.py` | 4 | passaram |
| S4-06 | `tests/integration/test_example_plugin.py` (roda também os testes do próprio plugin, `exemplos/plugin-exemplo/tests`) | 3 | passaram |
| S4-07 | `tests/unit/plugins/test_compat.py` | 21 | passaram |
| S4-08 | `tests/integration/test_branch.py` | 8 | passaram |
| S4-09 | `tests/integration/test_wait.py` | 6 | passaram |
| S4-10 | `tests/e2e/test_branch_wait_builder.py`, `web/tests/builderSprint4.test.ts`, `tests/unit/sdk/test_sprint4_tags.py` | 4 + 11 + 12 | passaram |
| S4-11 | `tests/integration/test_triggers.py`, `tests/e2e/test_alerts_triggers_ui.py` | 3 + 1 | passaram |
| S4-12 | `tests/integration/test_cli_s4.py` (D-1, D-2), `tests/e2e/test_branch_wait_builder.py` (D-24, D-25), `prettier` no `check` (D-26); D-27 por inspeção (`token` com `repr=False` no `ServerHandle`, `tests/integration/conftest.py`) | 4 + 2 | passaram |
| IR (DoR-1) | `tests/unit/ir/test_sprint4_ir.py` | 13 | passaram; hash de referência das pipelines antigas sem mudança |
| Pipelines de referência | `tests/integration/test_sprint4_fixtures.py` | 8 | passaram: tags ≡ blocos para `branch_nome`, `branch_booleano`, `branch_juncao`, `wait_arquivo`; todas rodam, inclusive `encadeada` |

## 3. Cobertura (linhas)

| Grupo | Cobertura | Piso |
|---|---|---|
| `pipeorc/ir` | 97,0 % | 80 % |
| `pipeorc/sdk` | 92,9 % | 80 % |
| `pipeorc/runner` | 92,8 % | 80 % |
| `pipeorc/server/engine` | 88,4 % | 80 % |
| outros | 92,8 % | 60 % |
| **Total** | **92 %** | — |

## 4. Falhas nas rodadas do `check` e o que foi feito

A primeira rodada completa deu 10 falhas, todas de testes antigos que não acompanhavam mudanças da sprint:

| Falha | Causa | Ajuste |
|---|---|---|
| Versão da interface diferente da do pacote | `web/package.json` em 0.4.0 e o pacote em 0.5.0.dev0 | Versão 0.5.0 nos três lugares (I-47) |
| Linhas do `doctor` | Linha nova de plugins (S4-04) | O teste confere a linha de plugins à parte (depende do que está instalado) |
| "Toda rota pede token" | O webhook de entrada se autentica pelo token do caminho (S4-11) e responde 404 a um token qualquer | Exceção explícita no teste, conferindo o 404 |
| 6 testes de navegador (lista de pipelines, reconexão D-11, token no endereço) | `/` agora abre a Visão geral (S4-01) | Os testes abrem `/pipelines`; o do token confere que `/` leva a `/overview` |
| Paralelismo do engine: run em 10,4 s, limite de 6 s | Medido: o mesmo run leva 2,6 s sem cobertura e 5 a 12 s com a cobertura medindo os subprocessos e a máquina carregada; os intervalos de despacho ficaram abaixo de 1 s | O teste passou a medir a demora de despacho entre passos (limite 3 s) em vez do tempo total; de passagem, a partida de cada passo ficou ~0,1 s mais leve (C-29) |

A segunda rodada teve só a falha de paralelismo (6,2 s), que levou à investigação acima. A terceira rodada passou inteira.

## 4a. Demonstração (roteiro G4), 2026-12-08

Rodada a pedido do PO num Edge visível e num servidor isolado (porta 7431, pasta de dados própria, plugin instalado numa pasta da demonstração, SMTP e webhook locais). Os cinco passos funcionaram: Visão geral com 7 runs de `vendas_diarias` (71,4 %), alertas por webhook e e-mail numa falha, plugin `exemplo.sql` na paleta e rodando, `branch` com ramo pulado, `wait` esperando um arquivo, webhook de entrada por `curl` (HTTP 202) e encadeamento com `fechamento`.

A demonstração achou 5 problemas que a suíte não via (C-30 a C-34 na [nota de implementação](../04-desenvolvimento/sprint-4.md#3-defeitos-corrigidos-de-passagem)). O mais importante: o erro do passo e do alerta era só o código de saída. Todos foram corrigidos com testes (`test_engine.py`, `test_secrets.py`, `test_alert_content.py`, `test_cli_s4.py`, `test_branch_wait_builder.py`). O `check` completo rodou de novo e os passos afetados foram repetidos na demonstração. O ajuste final de CSS do quadro de parâmetros (o nome do parâmetro não quebra) veio depois desse `check` e foi conferido com o rebuild da interface, o `prettier` e 11 testes de navegador do run.

## 5. Avisos conhecidos que não afetam o resultado

- Avisos do pytest `PytestRemovedIn10Warning` vindos do plugin do Playwright (fixture `base_url`), já presentes nas sprints anteriores.
- Nas últimas rodadas, também 3 `ResourceWarning` de limpeza no fim dos testes: duas conexões SQLite e um transporte de subprocesso do asyncio no Windows fechados só pelo coletor de lixo. Não afetam resultado; vão como débito D-31 para identificar o teste de origem.

## 6. Não coberto nesta execução

- **Testes Docker (33 pulados), incluindo a variante Docker do S3-13** (D-23). O Docker Desktop desta máquina continua sem responder; o check rodou com `PIPEORC_TEST_DOCKER=off`. Proposta P-3 na [retrospectiva](../06-refinamento/sprint-4.md).
- Envio de e-mail para um servidor SMTP real: os testes usam o receptor local `scripts/smtp_local.py` (I-46).
