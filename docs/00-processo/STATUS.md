# STATUS — acompanhamento do projeto

Atualizado em: **2026-11-30**

## Visão geral

| Etapa | Documentos de saída | Status | Gate |
|---|---|---|---|
| 0. Processo | [metodologia.md](metodologia.md) v1.0, [glossario.md](glossario.md) v1.1 | `Aprovado` | Fechado nos Gates 1 e 2 |
| 1. Planejamento | [01-visao-e-escopo.md](../01-planejamento/01-visao-e-escopo.md) v1.0, [02-blocos-funcionais.md](../01-planejamento/02-blocos-funcionais.md) v1.0, [03-perguntas-para-validacao.md](../01-planejamento/03-perguntas-para-validacao.md) v1.0 | `Aprovado` | **Gate 1 aprovado em 2026-11-22** |
| 2. Arquitetura | [00-plano-da-etapa.md](../02-arquitetura/00-plano-da-etapa.md), [relatorio-spikes.md](../02-arquitetura/relatorio-spikes.md), [adr/ (12 ADRs `Aceito`)](../02-arquitetura/adr/README.md), [01-arquitetura.md](../02-arquitetura/01-arquitetura.md), [02-plano-de-sprints.md](../02-arquitetura/02-plano-de-sprints.md) | `Aprovado` | **Gate 2 aprovado em 2026-11-22** |
| 3. Critérios de aceite | [00-plano-da-etapa.md](../03-criterios-aceite/00-plano-da-etapa.md), [01-definition-of-ready.md](../03-criterios-aceite/01-definition-of-ready.md), [02-definition-of-done.md](../03-criterios-aceite/02-definition-of-done.md), [sprint-0](../03-criterios-aceite/sprint-0.md) a [sprint-5](../03-criterios-aceite/sprint-5.md) | `Aprovado` | **Gate 3 aprovado em 2026-11-23** |
| 4–6. Sprint 0 — esqueleto andante | [critérios + evidências](../03-criterios-aceite/sprint-0.md), [nota de implementação](../04-desenvolvimento/sprint-0.md), [relatório de testes](../05-testes/sprint-0.md), [retrospectiva](../06-refinamento/sprint-0.md), [CHANGELOG](../../CHANGELOG.md) | `Aprovado` | **Gate da Sprint 0 aprovado em 2026-11-25**; código commitado no branch `sprint-0` (DoD F7) |
| 4–6. Sprint 2 — agendamento, confiabilidade e segredos | [critérios + evidências](../03-criterios-aceite/sprint-2.md), [nota de implementação](../04-desenvolvimento/sprint-2.md), [relatório de testes](../05-testes/sprint-2.md), [retrospectiva](../06-refinamento/sprint-2.md), [CHANGELOG](../../CHANGELOG.md) | `Aprovado` | Gate da Sprint 2 aprovado em 2026-11-30; código commitado no branch `sprint-2` (DoD F7); antecipada pelo PO em 2026-11-25 |
| 4–6. Sprint 1 — executor Docker | [critérios](../03-criterios-aceite/sprint-1.md) | **Bloqueada** | Pré-condição A1: Docker Desktop não instalado (conferido em 2026-11-30); herda a ressalva S2-12 |
| 4–6. Sprint 3 — construtor de blocos | [critérios](../03-criterios-aceite/sprint-3.md) | Liberada (pré-condições: Sprints 0 e 2 aprovadas) | Aguarda a escolha do PO |
| 4–6. Sprints 4 e 5 | — | Não iniciadas | — |
| 7. Entrega final | — | Não iniciada | — |

## Sprint 0 em números

| Item | Valor |
|---|---|
| Critérios | 42: 41 `Aceito`, 1 `Ressalva` (S0-31, levada para a Sprint 1) |
| Testes Python | 162 passaram (90 unitários, 45 integração, 2 equivalência, 16 de navegador) |
| Testes da interface | 25 passaram |
| Cobertura | 92 % no total; todos os pisos da DoD atendidos |
| Instalação por pipx | 49 s, 66 MB, wheel de 243 KB com a interface |

## Sprint 2 em números (gate aprovado em 2026-11-30)

| Item | Valor |
|---|---|
| Critérios | 17: 15 `Aceito`, 2 `Ressalva` (S2-11, permissão da chave fora do Linux; S2-12, parte Docker levada para a Sprint 1) |
| Testes Python | 222 passaram e 1 pulado no Windows (122 unitários, 71 integração, 2 equivalência, 28 de navegador) |
| Testes da interface | 60 passaram (7 arquivos) |
| Cobertura | 92 % no total; todos os pisos da DoD atendidos |
| Defeitos achados e corrigidos | 8 (4 deles só pela inspeção visual e pela demonstração), mais 3 lacunas de verificação fechadas |
| Versão | 0.2.0 |

## Spikes (P2)

| Spike | Estado | Observação |
|---|---|---|
| A — Tags (forma explícita) | Concluído, superado | Forma considerada pesada pelo PO; conclusões sobre descoberta mantidas |
| A2 — Tags simples com inferência | Concluído, OK (v0.3) | Virou o SDK de produto na Sprint 0 |
| B — Docker | B.1 concluído; **B.2 bloqueado** | Docker Desktop não instalado nesta máquina (WSL2 presente). Pendência A1 do PO antes da Sprint 1 |
| C — IR unificada | Concluído, OK | Virou o teste de equivalência da Sprint 0 |

## Próxima ação

**Product Owner:** escolher a próxima sprint: a Sprint 3 (construtor de blocos) está liberada; a Sprint 1 continua bloqueada até o Docker Desktop ser instalado (A1). Continua aberto: integrar `sprint-0` e `sprint-2` ao `main`.

**Agente:** iniciar a sprint que o PO escolher, a partir do branch `sprint-2`.

## Pendências abertas

| # | Pendência | Responsável | Necessária para |
|---|---|---|---|
| A1 | Instalar Docker Desktop e rodar `spikes/spike_b_docker/run_task_in_docker.py` | PO | Sprint 1 (pré-condição dura; fecha risco K3) |
| A2 | Repositório com remoto no GitHub? | PO | Não bloqueia; habilita CI em nuvem (D-7) |
| R-1 | Mover o projeto para fora do OneDrive, ou excluir `.venv` e `web\node_modules` da sincronização | PO | Recomendado; não bloqueia |

## Decisões recentes

| Data | Decisão |
|---|---|
| 2026-11-30 | Gate da Sprint 2 aprovado; I-16 (roda do mouse rola a página, não move o grafo) e I-18 (`run_once` não duplica um disparo no horário) aceitas; S2-11 e S2-12 com ressalva |
| 2026-11-25 | Ordem das sprints alterada: Sprint 2 antecipada, antes da Sprint 1 (Docker ainda ausente) |
| 2026-11-25 | Gate da Sprint 0 aprovado; Emenda 1 do ADR-0005 (parâmetros da pipeline na IR) aceita; S0-31 com ressalva |
| 2026-11-23 | Gate 3 aprovado; Sprint 0 iniciada |
| 2026-11-22 | Gate 2 aprovado em bloco: 11 ADRs restantes, arquitetura, plano de sprints, glossário v1.1 |
| 2026-11-22 | A3: interface e CLI em pt-BR com catálogo de textos; código, API e identificadores em inglês (recomendação aceita) |
| 2026-11-22 | Tags: T1–T4 e C1–C2 (ver ADR-0003) |

## Histórico de gates

| Data | Gate | Decisão | Ressalvas aceitas |
|---|---|---|---|
| 2026-11-22 | Gate 1 (Planejamento) | **Aprovado.** Q1–Q10 respondidas; P1–P8 aceitos. | Nome do produto adiado para o final (Q8); identificador técnico `pipeorc` no código. Servidor remoto fora do MVP (Q1). |
| 2026-11-22 | Gate 2 (Arquitetura) | **Aprovado.** 12 ADRs `Aceito`; arquitetura e plano de sprints v1.0. | Spike B.2 pendente de Docker (A1) até a Sprint 1; remoto GitHub (A2) em aberto sem bloquear. |
| 2026-11-23 | Gate 3 (Critérios de aceite) | **Aprovado** em bloco; Sprint 0 iniciada. | — |
| 2026-11-25 | Gate da Sprint 0 | **Aprovado.** 41 critérios `Aceito`, S0-31 `Ressalva`; Emenda 1 do ADR-0005 aceita. | S0-31 (memória por tarefa) vai para a Sprint 1 com S1-08. |
| 2026-11-30 | Gate da Sprint 2 | **Aprovado.** 15 critérios `Aceito`, S2-11 e S2-12 `Ressalva`; decisões I-16 e I-18 aceitas. | S2-11: permissão da chave do cofre verificada só quando houver CI em Linux (D-7, D-18). S2-12: segredos no executor Docker vão para a Sprint 1. |

## Registro de mudanças deste arquivo

| Data | Mudança |
|---|---|
| 2026-11-22 | Criação; Etapa 0 e Etapa 1 em rascunho |
| 2026-11-22 | Gate 1 aprovado; Etapa 2 iniciada |
| 2026-11-22 | Spikes executados; ADRs, arquitetura e plano de sprints entregues para o Gate 2 |
| 2026-11-22 | Feedback do PO sobre as tags; spike A2; ADR-0003/0004 v0.2; glossário v1.1 em validação |
| 2026-11-22 | T1–T4 respondidas (só dados ordenam); spike A2 v0.3; ADR-0003 v0.3 |
| 2026-11-22 | C1/C2 confirmados pelo PO; ADR-0003 `Aceito` v1.0 |
| 2026-11-22 | Gate 2 aprovado; Etapa 3 entregue para o Gate 3 |
| 2026-11-23 | Gate 3 aprovado; Sprint 0 iniciada |
| 2026-11-25 | Sprint 0 implementada e verificada; entregue para o gate |
| 2026-11-25 | Gate da Sprint 0 aprovado; Sprint 1 bloqueada por A1 |
| 2026-11-25 | Código da Sprint 0 commitado no branch `sprint-0` (DoD F7) |
| 2026-11-25 | Sprint 2 antecipada pelo PO e iniciada no branch `sprint-2` |
| 2026-11-30 | Sprint 2 implementada e verificada; entregue para o gate |
| 2026-11-30 | Gate da Sprint 2 aprovado; ressalva S2-12 levada para a Sprint 1; Sprint 3 liberada |
| 2026-11-30 | Código da Sprint 2 commitado no branch `sprint-2` (DoD F7) |
