# Sprint 0 — Retrospectiva e débitos (ciclo DevOps)

| Campo | Valor |
|---|---|
| Status | `Aprovado` — gate da Sprint 0 em 2026-11-25 |
| Data | 2026-11-25 |

## 1. O que funcionou

- **Spikes antes do código.** A inferência das tags (spike A2) virou código de produto quase sem mudança; os 11 casos de borda e os 8 erros do spike viraram testes diretamente.
- **IR como coluna vertebral.** O teste de equivalência tags ≡ blocos passou de primeira, porque o construtor programático e as tags produzem o mesmo modelo Pydantic.
- **Fronteiras testadas, não só documentadas.** O teste de fronteira de pacotes pegou cedo que a configuração precisava sair do servidor para a CLI poder usá-la.
- **Testes de integração com servidor real.** Subir uvicorn de verdade em cada teste revelou dois problemas que testes com cliente em memória não mostrariam: o fechamento do gerador SSE e a ordem entre resposta e despacho do run.

## 2. O que não funcionou ou custou mais que o previsto

| Ponto | Efeito | Ajuste |
|---|---|---|
| Formatação do Rich na CLI interpretava `[tarefa]` como marcação | Nomes de tarefa sumiam da saída do `--watch` | Escape explícito; teste cobre |
| `--watch` perdia as primeiras transições (assinatura abria depois do despacho) | Usuário não via as tarefas iniciais entrando em fila | Replay por `Last-Event-ID: 0` |
| A inspeção visual achou dois problemas que os testes não pegaram (grafo e traceback) | Sem ela, a "visualização completa" pedida pelo PO teria saído com erro de leitura | Manter a inspeção visual da interface como passo fixo do gate |
| Windows PowerShell 5.1 aborta scripts por qualquer linha em stderr | `check.ps1` falhava sem falha real | Script decide só pelo código de saída |
| O projeto está dentro do **OneDrive** | `.venv` e `web/node_modules` geram milhares de arquivos sincronizados; o diretório de dados padrão fica fora do OneDrive, então o banco não corre risco | Recomendação ao PO (R-1) |

## 3. Débitos técnicos registrados

| # | Débito | Impacto | Quando tratar |
|---|---|---|---|
| D-1 | Saída da CLI em pipe fechado (ex.: `pipeorc runs \| head`) mostra traceback no Windows | Cosmético | Sprint 2 |
| D-2 | `pipeorc logs --follow` segue uma tarefa por vez | Usabilidade | Sprint 2 |
| D-3 | Lockfile Python gerado com `pip freeze` (`requirements-dev.lock`): fixa versões, mas não separa dependências de execução e de desenvolvimento nem guarda hashes | Reprodutibilidade parcial | Sprint 1, com `uv` ou `pip-tools` (decisão rápida do PO) |
| D-4 | Bus de eventos em memória: reinício do servidor perde o histórico de replay (o estado continua no banco) | A CLI reconsulta o run; sem perda de dados | Fase 2 (worker separado) |
| D-5 | Entradas grandes entre tarefas passam por `inputs.json` | Desempenho com dados volumosos | Documentar boas práticas na Sprint 5 |
| D-6 | Cobertura de `python -m` executados em subprocesso não é medida | Os números de cobertura subestimam runner e descoberta | Avaliar `coverage` com subprocessos na Sprint 1 |
| D-7 | CI em nuvem ainda não existe (pendência A2) | `scripts/check` é rodado localmente, só no Windows | Quando houver remoto no GitHub |
| D-8 | Aviso do asyncio no Windows ao coletar transportes de subprocesso encerrados (testes do executor Local) | Cosmético | Sprint 1 |
| D-9 | No grafo, o nó invisível de início fixa as origens na primeira coluna; pipelines muito largas ainda podem gerar cruzamentos | Legibilidade em pipelines grandes | Sprint 3, junto com o construtor |

## 4. Recomendações ao PO

| # | Recomendação |
|---|---|
| R-1 | Mover a pasta do projeto para fora do OneDrive (ex.: `C:\dev\pipe-orchestrator`), ou excluir `.venv` e `web\node_modules` da sincronização. O git já é o mecanismo de versão. |
| R-2 | Instalar o Docker Desktop antes da Sprint 1 (pendência A1); sem ele a Sprint 1 não pode começar. |

## 5. Itens que entram na próxima sprint

Os débitos D-3 e D-6, mais qualquer ressalva que o PO registrar no gate da Sprint 0.
