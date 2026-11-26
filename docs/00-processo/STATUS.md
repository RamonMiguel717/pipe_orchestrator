# STATUS — acompanhamento do projeto

Atualizado em: **2026-11-25**

## Visão geral

| Etapa | Documentos de saída | Status | Gate |
|---|---|---|---|
| 0. Processo | [metodologia.md](metodologia.md) v1.0, [glossario.md](glossario.md) v1.1 | `Aprovado` | Fechado nos Gates 1 e 2 |
| 1. Planejamento | [01-visao-e-escopo.md](../01-planejamento/01-visao-e-escopo.md) v1.0, [02-blocos-funcionais.md](../01-planejamento/02-blocos-funcionais.md) v1.0, [03-perguntas-para-validacao.md](../01-planejamento/03-perguntas-para-validacao.md) v1.0 | `Aprovado` | **Gate 1 aprovado em 2026-11-22** |
| 2. Arquitetura | [00-plano-da-etapa.md](../02-arquitetura/00-plano-da-etapa.md), [relatorio-spikes.md](../02-arquitetura/relatorio-spikes.md), [adr/ (12 ADRs `Aceito`)](../02-arquitetura/adr/README.md), [01-arquitetura.md](../02-arquitetura/01-arquitetura.md), [02-plano-de-sprints.md](../02-arquitetura/02-plano-de-sprints.md) | `Aprovado` | **Gate 2 aprovado em 2026-11-22** |
| 3. Critérios de aceite | [00-plano-da-etapa.md](../03-criterios-aceite/00-plano-da-etapa.md), [01-definition-of-ready.md](../03-criterios-aceite/01-definition-of-ready.md), [02-definition-of-done.md](../03-criterios-aceite/02-definition-of-done.md), [sprint-0](../03-criterios-aceite/sprint-0.md) a [sprint-5](../03-criterios-aceite/sprint-5.md) | `Aprovado` | **Gate 3 aprovado em 2026-11-23** |
| 4–6. Sprint 0 — esqueleto andante | [critérios + evidências](../03-criterios-aceite/sprint-0.md), [nota de implementação](../04-desenvolvimento/sprint-0.md), [relatório de testes](../05-testes/sprint-0.md), [retrospectiva](../06-refinamento/sprint-0.md), [CHANGELOG](../../CHANGELOG.md) | `Aprovado` | **Gate da Sprint 0 aprovado em 2026-11-25**; código commitado no branch `sprint-0` (DoD F7) |
| 4–6. Sprint 1 — executor Docker | [critérios](../03-criterios-aceite/sprint-1.md) | **Bloqueada** | Pré-condição A1: Docker Desktop não instalado |
| 4–6. Sprints 2 a 5 | — | Não iniciadas | — |
| 7. Entrega final | — | Não iniciada | — |

## Sprint 0 em números

| Item | Valor |
|---|---|
| Critérios | 42: 41 `Aceito`, 1 `Ressalva` (S0-31, levada para a Sprint 1) |
| Testes Python | 162 passaram (90 unitários, 45 integração, 2 equivalência, 16 de navegador) |
| Testes da interface | 25 passaram |
| Cobertura | 92 % no total; todos os pisos da DoD atendidos |
| Instalação por pipx | 49 s, 66 MB, wheel de 243 KB com a interface |

## Spikes (P2)

| Spike | Estado | Observação |
|---|---|---|
| A — Tags (forma explícita) | Concluído, superado | Forma considerada pesada pelo PO; conclusões sobre descoberta mantidas |
| A2 — Tags simples com inferência | Concluído, OK (v0.3) | Virou o SDK de produto na Sprint 0 |
| B — Docker | B.1 concluído; **B.2 bloqueado** | Docker Desktop não instalado nesta máquina (WSL2 presente). Pendência A1 do PO antes da Sprint 1 |
| C — IR unificada | Concluído, OK | Virou o teste de equivalência da Sprint 0 |

## Próxima ação

**Product Owner:**
1. Integrar o branch `sprint-0` ao `main` quando quiser (o commit já foi feito, a pedido do PO).
2. Decidir a ordem: instalar o Docker Desktop e seguir para a Sprint 1, ou antecipar a Sprint 2 (agendamento, confiabilidade e segredos), que não depende de Docker.

**Agente:** iniciar a sprint que o PO escolher.

## Pendências abertas

| # | Pendência | Responsável | Necessária para |
|---|---|---|---|
| A1 | Instalar Docker Desktop e rodar `spikes/spike_b_docker/run_task_in_docker.py` | PO | Sprint 1 (pré-condição dura; fecha risco K3) |
| A2 | Repositório com remoto no GitHub? | PO | Não bloqueia; habilita CI em nuvem (D-7) |
| R-1 | Mover o projeto para fora do OneDrive, ou excluir `.venv` e `web\node_modules` da sincronização | PO | Recomendado; não bloqueia |

## Decisões recentes

| Data | Decisão |
|---|---|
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
