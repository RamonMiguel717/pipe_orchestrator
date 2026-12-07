# Sprint 1 — Retrospectiva e débitos (ciclo DevOps)

| Campo | Valor |
|---|---|
| Status | `Aprovado` — gate da Sprint 1 em 2026-12-06; P-1 e P-2 aceitas no mesmo dia; D-22 decidido em 2026-12-07 (opção A, na Sprint 3) |
| Data | 2026-12-06 |
| Versão entregue | 0.3.0 (`pyproject.toml`, `pipeorc/__init__.py`, `web/package.json`) |

## 1. O que funcionou

- **Spike B feito antes da sprint.** O protocolo testado no spike (runner montado, `/work`, `outputs.json`) virou o executor quase sem mudança. O runner rodou em `python:3.12-slim`, sem nada do produto instalado, já na primeira tentativa.
- **Cliente Docker falso para os caminhos de erro.** 19 testes de unidade cobrem estouro de memória, falha no download, criação que estoura o tempo e relógio do Docker destoante, sem precisar do Docker. Os testes com Docker real ficam com o comportamento de ponta a ponta.
- **Teste de contrato comum aos executores (S1-15).** Local e Docker passam no mesmo conjunto; um executor futuro entra no mesmo teste.
- **Demonstração e inspeção visual com a suíte já verde** acharam de novo o que os testes não pegavam: linhas repetidas no `run --watch` (C-11) e o mesmo horário para linhas escritas com 1 s de intervalo (C-12). As duas correções ganharam teste.
- **Cobertura do código em subprocesso (D-6).** O runner passou de 89,4 % para 94,4 % sem mudar o código: passou a ser medido.

## 2. O que não funcionou ou custou mais que o previsto

| Ponto | Efeito | Ajuste |
|---|---|---|
| Docker Desktop em economia de recursos | Na primeira rodada, todos os testes Docker foram pulados: o diagnóstico desistia depois de 5 s | Espera de até 20 s no diagnóstico e de até 120 s nas chamadas do executor (I-30, C-8) |
| Criação de contêiner que levou mais de 30 s numa rodada | O cliente desistiu e o contêiner, criado depois, ficou para trás | Remoção pelo nome e 4 caracteres aleatórios no nome (C-9, I-22) |
| Contêineres de rodadas anteriores dos testes | Um teste de rótulos contava contêineres que não eram dele | Rótulo `pipeorc.home` por instalação e ids de run únicos nos testes |
| Thread de leitura dos logs | Ao encerrar o servidor, a thread tentava entregar linhas a um loop já fechado | Entrega protegida (C-13) |
| Horário das linhas (I-26) | A primeira versão usava a hora de chegada, e o teste só conferia o intervalo entre a primeira e a última linha | Horário do Docker por linha; o teste confere cada intervalo. Lição: conferir cada par de valores, não só os extremos |
| Tempo da suíte | O `check` completo passou de 271 s (Sprint 2) para cerca de 10 min com os testes Docker: subir cada contêiner leva de 1 a 8 s no Docker Desktop | README explica como pular os testes Docker numa rodada rápida (`PIPEORC_TEST_DOCKER=off`); o `check` do gate roda com eles |

## 3. Propostas para o PO decidir no gate

| # | Proposta | Hoje | Efeito |
|---|---|---|---|
| P-1 | Quando o run não começa (executor indisponível ou segredo inexistente), os passos pulados mostram só "o run não começou" e o motivo completo aparece uma vez, no run | O motivo inteiro aparece em cada passo: no `run --watch`, 5 linhas iguais e mais uma no fim; na interface, a coluna "Erro" de cada passo começa com a mesma frase, cortada. Comportamento herdado da Sprint 2 (S2-14) | Leitura mais limpa na CLI e na interface. A API continua com o motivo no run. Custo pequeno (engine, `--watch` e um teste); entraria no início da Sprint 3 |
| P-2 | Fechar o débito D-8 (aviso do asyncio no Windows) | Mitigado na Sprint 1; não apareceu em nenhuma execução completa das Sprints 2 e 1 | Menos um item aberto; se voltar a aparecer, abre-se um novo com a evidência |

**Decisão do PO (2026-12-06):** P-1 e P-2 aceitas. A P-1 entra no início da Sprint 3; a P-2 fecha o D-8.

## 4. Débitos técnicos novos

| # | Débito | Impacto | Quando tratar |
|---|---|---|---|
| D-19 | Os lockfiles valem só para Windows: o `pip-compile` resolve para a plataforma em que roda e inclui `pywin32` sem condição | Instalar por `requirements.lock` em Linux falha; o `pyproject.toml` continua valendo em qualquer sistema | Com o CI em Linux (D-7): gerar um par de lockfiles por plataforma |
| D-20 | Imagens baixadas pelo pipeorc ficam no Docker | Ocupam disco (`python:3.12-slim` ocupa 179 MB nesta máquina); a remoção é pelo próprio Docker (`docker image prune`) | Aceito como está; reavaliar se o PO quiser limpeza pelo `doctor` |
| D-21 | Com o Docker parado, o `doctor` não mostra a linha de contêineres esquecidos | Não há como listar sem o Docker; a linha volta quando ele liga | Aceito como está |
| D-22 | Com o Docker Desktop no motor próprio (sem WSL2), toda pasta montada num contêiner precisa estar em *Settings → Resources → File sharing*; senão o Docker Desktop pergunta a cada pasta nova. O pipeorc cria uma pasta por tentativa (`runs\<run>\<tarefa>\attempt-N`), então a pergunta apareceria a cada run. Achado em 2026-12-06, depois do gate, numa sessão paralela | Na máquina do PO, resolvido ao compartilhar `C:\Users\ramon`. Outro usuário veria o aviso a cada passo Docker, e responder "No" falha o passo | **Decidido pelo PO em 2026-12-07: opção A**, item técnico da Sprint 3. Opções eram: A: o `doctor` confere se a pasta de dados e a do projeto estão compartilhadas e diz como fazer (pequena). Opção B: o executor copia os arquivos para dentro e para fora do contêiner em vez de montar pastas (maior; muda a Emenda 1 do ADR-0009) |

## 5. Situação dos débitos anteriores

| # | Situação |
|---|---|
| D-1 (pipe fechado na CLI) | Aberto |
| D-2 (`logs --follow` de uma tarefa) | Aberto |
| D-3 (lockfile completo) | **Atendido** (DoR-5): `requirements.lock` e `requirements-dev.lock` com hashes; ver D-19 |
| D-6 (cobertura em subprocesso) | **Atendido** |
| D-7 (CI em nuvem) | Aberto; depende do remoto no GitHub (pendência A2) |
| D-8 (aviso do asyncio no Windows) | **Fechado** (P-2, aceita em 2026-12-06) |
| D-9 (cruzamentos em grafos largos) | Aberto, na Sprint 3 |
| D-10 (próxima tentativa de retry na API) | Aberto, na Sprint 4 |
| D-11 (interface não reabre `/events` depois de reiniciar o servidor) | Aberto, na Sprint 3 |
| D-12 (gatilho `schedule` no navegador) | Aceito como está |
| D-13 (segredos e tokens pela interface) | Proposto para a Sprint 5 |
| D-14 (relógio injetado no engine) | Aberto; a suíte ficou mais lenta pelos testes Docker, não pelos de engine |
| D-15 (fuso `local` e horário de verão) | Documentado; revisar na Sprint 5 |
| D-16 (altura fixa do grafo) | Aberto, na Sprint 3 |
| D-17 (CLI mostra horários em UTC) | Aberto, na Sprint 3. Na demonstração, `pipeorc runs` também mostra "criado em" e "terminado em" em UTC; entra no mesmo item |
| D-18 (permissão da chave do cofre em Linux) | Aberto, com o CI (D-7) |

## 6. Itens que vão para a próxima sprint

A Sprint 3 (construtor de blocos) recebe D-9, D-11, D-16 e D-17, como já previsto, e a P-1, aceita pelo PO. Desta sprint, nenhum critério obrigatório fica pendente.
