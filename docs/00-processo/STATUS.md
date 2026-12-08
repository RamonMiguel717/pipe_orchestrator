# STATUS — acompanhamento do projeto

Atualizado em: **2026-12-08**

## Visão geral

| Etapa | Documentos de saída | Status | Gate |
|---|---|---|---|
| 0. Processo | [metodologia.md](metodologia.md) v1.0, [glossario.md](glossario.md) v1.1 | `Aprovado` | Fechado nos Gates 1 e 2 |
| 1. Planejamento | [01-visao-e-escopo.md](../01-planejamento/01-visao-e-escopo.md) v1.0, [02-blocos-funcionais.md](../01-planejamento/02-blocos-funcionais.md) v1.0, [03-perguntas-para-validacao.md](../01-planejamento/03-perguntas-para-validacao.md) v1.0 | `Aprovado` | **Gate 1 aprovado em 2026-11-22** |
| 2. Arquitetura | [00-plano-da-etapa.md](../02-arquitetura/00-plano-da-etapa.md), [relatorio-spikes.md](../02-arquitetura/relatorio-spikes.md), [adr/ (12 ADRs `Aceito`)](../02-arquitetura/adr/README.md), [01-arquitetura.md](../02-arquitetura/01-arquitetura.md), [02-plano-de-sprints.md](../02-arquitetura/02-plano-de-sprints.md) | `Aprovado` | **Gate 2 aprovado em 2026-11-22** |
| 3. Critérios de aceite | [00-plano-da-etapa.md](../03-criterios-aceite/00-plano-da-etapa.md), [01-definition-of-ready.md](../03-criterios-aceite/01-definition-of-ready.md), [02-definition-of-done.md](../03-criterios-aceite/02-definition-of-done.md), [sprint-0](../03-criterios-aceite/sprint-0.md) a [sprint-5](../03-criterios-aceite/sprint-5.md) | `Aprovado` | **Gate 3 aprovado em 2026-11-23** |
| 4–6. Sprint 0 — esqueleto andante | [critérios + evidências](../03-criterios-aceite/sprint-0.md), [nota de implementação](../04-desenvolvimento/sprint-0.md), [relatório de testes](../05-testes/sprint-0.md), [retrospectiva](../06-refinamento/sprint-0.md), [CHANGELOG](../../CHANGELOG.md) | `Aprovado` | **Gate da Sprint 0 aprovado em 2026-11-25**; código commitado no branch `sprint-0` (DoD F7) |
| 4–6. Sprint 2 — agendamento, confiabilidade e segredos | [critérios + evidências](../03-criterios-aceite/sprint-2.md), [nota de implementação](../04-desenvolvimento/sprint-2.md), [relatório de testes](../05-testes/sprint-2.md), [retrospectiva](../06-refinamento/sprint-2.md), [CHANGELOG](../../CHANGELOG.md) | `Aprovado` | Gate da Sprint 2 aprovado em 2026-11-30; código commitado no branch `sprint-2` (DoD F7); antecipada pelo PO em 2026-11-25 |
| 4–6. Sprint 1 — executor Docker | [critérios + evidências](../03-criterios-aceite/sprint-1.md), [nota de implementação](../04-desenvolvimento/sprint-1.md), [relatório de testes](../05-testes/sprint-1.md), [retrospectiva](../06-refinamento/sprint-1.md), [CHANGELOG](../../CHANGELOG.md) | `Aprovado` | Gate da Sprint 1 aprovado em 2026-12-06; código commitado no branch `sprint-1` e enviado ao GitHub a pedido do PO (DoD F7); escolhida pelo PO antes da Sprint 3; herdou S0-31, S2-12, D-3, D-6 e D-8 |
| 4–6. Sprint 3 — construtor de blocos | [critérios + evidências](../03-criterios-aceite/sprint-3.md), [nota de implementação](../04-desenvolvimento/sprint-3.md), [relatório de testes](../05-testes/sprint-3.md), [CHANGELOG](../../CHANGELOG.md), [Guia do usuário](../07-entrega-final/guia-do-usuario.md) (seção do construtor), [retrospectiva](../06-refinamento/sprint-3.md) | `Aprovado` | **Gate da Sprint 3 aprovado com ressalva em 2026-12-08** (S3-13: variante Docker não rodou, Docker Desktop travado; vai para a Sprint 4); branch `sprint-3` a partir de `fora-de-sprint-2026-12-07`; versão 0.4.0 |
| 4–6. Sprint 4 — observabilidade, alertas, plugins, `branch`/`wait` e gatilhos | [critérios + decisões de DoR](../03-criterios-aceite/sprint-4.md) (DoR-1 a DoR-15, lista fechada do S4-12), Emenda 2 do ADR-0005 e Emenda 1 do ADR-0004, [nota de implementação](../04-desenvolvimento/sprint-4.md), [relatório de testes](../05-testes/sprint-4.md), [retrospectiva](../06-refinamento/sprint-4.md), [CHANGELOG](../../CHANGELOG.md), [Guia do usuário](../07-entrega-final/guia-do-usuario.md) v0.4 | `Aprovado` | **Gate da Sprint 4 aprovado com ressalva em 2026-12-08** (D-23: variante Docker do S3-13 não rodou, Docker Desktop sem responder; vai para a Sprint 5); código commitado no branch `sprint-4` (a partir de `sprint-3`) e enviado ao GitHub a pedido do PO (DoD F7); versão 0.5.0 |
| 4–6. Sprint 5 | — | Não iniciada | DoR depende do ambiente de produção (pendência A-4) |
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

## Sprint 1 em números (gate aprovado em 2026-12-06)

| Item | Valor |
|---|---|
| Critérios | 15 `Aceito`; herdados S0-31, S2-12, D-3 e D-6 atendidos, D-8 mitigado |
| Testes Python | 285 passaram e 1 pulado no Windows (141 unitários, 87 integração, 25 em `tests/docker`, 2 equivalência, 31 de navegador); 32 usam o Docker real e pulam com motivo sem ele |
| Cobertura | 92 % no total; todos os pisos da DoD atendidos (90 % sem Docker) |
| Testes da interface | 62 passaram (8 arquivos) |
| Defeitos achados e corrigidos | 8 (C-6 a C-13 na nota de implementação); 2 deles (C-11 e C-12) só pela demonstração e pela inspeção visual |
| Versão | 0.3.0 |

## Sprint 3 em números (gate aprovado com ressalva em 2026-12-08)

| Item | Valor |
|---|---|
| Critérios | 14: 13 `Aceito`, 1 `Ressalva` (S3-13, variante Docker levada para a Sprint 4) |
| Versão | 0.4.0 |
| Herdados | P-1, D-9, D-11, D-16, D-17 e D-22 feitos |
| Testes Python | 367 passaram e 34 pulados (168 unitários, 127 integração, 6 equivalência, 75 de navegador, 25 em `tests/docker`); 33 pulados pedem Docker |
| Testes da interface | 114 passaram (13 arquivos) |
| Cobertura | 93 % no total; todos os pisos da DoD atendidos |
| Defeitos achados e corrigidos | 11 (C-14 a C-24): 2 vindos da Sprint 0 (rótulos em inglês e contraste do tipo `test`), 1 só pela demonstração (blocos ilegíveis em pipelines longas) |
| Interface | JS principal 334 kB (102 kB gzip); Monaco 2,8 MB (736 kB gzip) carregado só no construtor |

## Sprint 4 em números (gate aprovado com ressalva em 2026-12-08)

| Item | Valor |
|---|---|
| Critérios | 12 `Aceito` (S4-01 a S4-12); ressalva: D-23 (variante Docker do S3-13) levado para a Sprint 5 |
| Versão | 0.5.0 |
| Herdados | D-1, D-2, D-10, D-24, D-25, D-26 e D-27 feitos; D-23 (variante Docker do S3-13) **não rodou**, Docker Desktop sem responder |
| Testes Python | 475 passaram e 34 pulados (221 unitários, 174 integração, 6 equivalência, 83 de navegador, 25 em `tests/docker`); 33 pulados pedem Docker |
| Testes da interface | 125 passaram (14 arquivos) |
| Cobertura | 92 % no total; todos os pisos da DoD atendidos |
| Demonstração G4 | Os 5 passos funcionaram; achou 5 problemas (C-30 a C-34), corrigidos antes do gate |
| Defeitos achados e corrigidos | 10 (C-25 a C-34): o C-25 (ramo não escolhido rodava numa junção) achado pelas pipelines de referência; C-30 a C-34 pela demonstração G4 (erro do passo sem a exceção, linhas ao vivo sem hora, parâmetro longo, ramo pulado em vermelho, receptor SMTP de teste) |
| Dependências novas | Só `prettier` (desenvolvimento da interface); nenhuma Python |
| Interface | JS principal 354 kB (107 kB gzip) |

## Spikes (P2)

| Spike | Estado | Observação |
|---|---|---|
| A — Tags (forma explícita) | Concluído, superado | Forma considerada pesada pelo PO; conclusões sobre descoberta mantidas |
| A2 — Tags simples com inferência | Concluído, OK (v0.3) | Virou o SDK de produto na Sprint 0 |
| B — Docker | Concluído, OK (B.2 em 2026-12-06) | Docker Desktop 29.10.1 na máquina do PO; primeiro log em 9,9 s com o motor recém-ligado, 1,4–3,4 s depois. Risco K3 fechado |
| C — IR unificada | Concluído, OK | Virou o teste de equivalência da Sprint 0 |

## Próxima ação

**Agente:** DoR da Sprint 5 (com D-23 como item herdado).

**Product Owner:** decidir a P-3 (reiniciar o Docker Desktop para rodar a variante Docker do S3-13); definir o ambiente de produção (A-4) até o DoR da Sprint 5.

## Pendências abertas

| # | Pendência | Responsável | Necessária para |
|---|---|---|---|
| R-1 | Mover o projeto para fora do OneDrive, ou excluir `.venv` e `web\node_modules` da sincronização | PO | Recomendado; não bloqueia |
| A-4 | Definir onde o pipeorc roda em produção (esta máquina Windows, servidor Windows, servidor Linux com Docker). Em aberto desde 2026-12-07 | PO | DoR da Sprint 5 (instalador, serviço, imagem do servidor) |

## Decisões recentes

| Data | Decisão |
|---|---|
| 2026-12-08 | Gate da Sprint 4 aprovado com ressalva: S4-01 a S4-12 `Aceito`; D-23 (variante Docker do S3-13) vai para a Sprint 5 |
| 2026-12-06 | Sprint 1 commitada no branch `sprint-1` e enviada ao GitHub (`origin`); A2 resolvida: o remoto existe. O branch leva junto os commits das Sprints 0 e 2 |
| 2026-12-06 | Emenda 1 do ADR-0009 aceita; P-1 aceita (vai para a Sprint 3); P-2 aceita (D-8 fechado) |
| 2026-12-07 | DoR da Sprint 3 aprovado (DoR-1 a DoR-11, modelos de código por tipo); Sprint 3 em andamento |
| 2026-12-07 | Objetivo do PO: V1 em produção. Escopo: plano completo, na ordem (Sprints 3, 4 e 5, depois a Entrega final). Ambiente de produção ainda em aberto (A-4). D-22 decidido: opção A (o `doctor` orienta), na Sprint 3 |
| 2026-12-07 | Excluir pipeline (botão e `pipeorc delete`) e mensagem clara para pasta movida, a pedido do PO depois do Guia do usuário: corrigidos o 500 do `DELETE /pipelines` com runs e o "erro interno do engine" quando o arquivo da pipeline muda de lugar. Fora de sprint; ainda sem commit |
| 2026-12-07 | Página Operação na interface, a pedido do PO: as operações do `pipeorc-menu.cmd` (registrar, rodar, runs, diagnóstico, reiniciar, atualizar, parar) pelo navegador. Fora de sprint, como o menu; ainda sem commit |
| 2026-12-06 | `pipeorc-menu.cmd` criado a pedido do PO, para testes rápidos no Windows |
| 2026-12-06 | Gate da Sprint 1 aprovado (15 critérios `Aceito`) |
| 2026-12-06 | Sprint 1 entregue para o gate (versão 0.3.0) |
| 2026-12-06 | A1 resolvida: Docker Desktop instalado pelo PO; spike B.2 passou; Sprint 1 liberada |
| 2026-12-06 | DoR da Sprint 1 aprovado: DoR-1 (SDK do Docker obrigatório), DoR-2 (1 GB e 1 CPU por contêiner), DoR-3 (comando do `@container`), DoR-4 (`exemplos/etl_docker.py`), DoR-5 (`pip-tools`) |
| 2026-12-06 | Ordem: Sprint 1 antes da Sprint 3 (o PO tinha iniciado a Sprint 3 e mudou ao ter o Docker funcionando) |
| 2026-12-06 | Sprint 3 escolhida e iniciada pelo PO (branch `sprint-3`) |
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
| 2026-12-06 | Gate da Sprint 1 | **Aprovado.** 15 critérios `Aceito`; S0-31 e S2-12 atendidas. | Nenhuma. No mesmo dia: Emenda 1 do ADR-0009, P-1 e P-2 aceitas; D-22 aguarda decisão. |
| 2026-12-08 | Gate da Sprint 3 | **Aprovado com ressalva.** 13 critérios `Aceito`, S3-13 `Ressalva`. | S3-13: variante Docker não rodou (Docker Desktop travado); vai para a Sprint 4 como D-23. |
| 2026-12-08 | Gate da Sprint 4 | **Aprovado com ressalva.** S4-01 a S4-12 `Aceito`; D-1, D-2, D-10, D-24 a D-27 atendidos; demonstração G4 com C-30 a C-34 corrigidos antes do gate. | D-23 (variante Docker do S3-13) segue aberto e vai para a Sprint 5. |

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
| 2026-12-06 | Sprint 3 iniciada (DoR); A1 resolvida com o spike B.2; Sprint 1 liberada |
| 2026-12-06 | Sprint 1 antes da Sprint 3 por decisão do PO; branch `sprint-1`; DoR da Sprint 1 em validação |
| 2026-12-06 | DoR da Sprint 1 aprovado; Sprint 1 em andamento |
| 2026-12-06 | Sprint 1 entregue para o gate; gate aprovado no mesmo dia |
| 2026-12-06 | Emenda 1 do ADR-0009, P-1 e P-2 aceitas; menu `.cmd` para testes rápidos |
| 2026-12-06 | Código da Sprint 1 commitado no branch `sprint-1` e enviado ao GitHub (DoD F7) |
| 2026-12-07 | Página Operação na interface (operações do `pipeorc-menu.cmd` pelo navegador), a pedido do PO |
| 2026-12-07 | Guia do usuário; exclusão de pipeline e mensagem para pasta movida, a pedido do PO |
| 2026-12-07 | Escopo do V1 e D-22 decididos; DoR da Sprint 3 aprovado; Sprint 3 em andamento |
| 2026-12-08 | Gate da Sprint 3 aprovado com ressalva (S3-13 Docker); código commitado no branch `sprint-3` e enviado ao GitHub |
| 2026-12-08 | DoR da Sprint 4 aprovada (DoR-1 a DoR-15, lista fechada do S4-12, Emenda 2 do ADR-0005, Emenda 1 do ADR-0004); branch `sprint-4`; Sprint 4 em andamento |
| 2026-12-08 | Sprint 4 implementada e verificada (versão 0.5.0); entregue para o gate |
| 2026-12-08 | Gate da Sprint 4 aprovado com ressalva (D-23 vai para a Sprint 5); código commitado no branch `sprint-4` e enviado ao GitHub |
