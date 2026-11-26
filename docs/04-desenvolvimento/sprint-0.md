# Sprint 0 — Nota de implementação

| Campo | Valor |
|---|---|
| Status | `Aprovado` — gate da Sprint 0 em 2026-11-25 |
| Período | 2026-11-23 a 2026-11-25 |
| Critérios | [sprint-0.md](../03-criterios-aceite/sprint-0.md) (S0-01 a S0-42) |

## 1. O que foi construído

```
exemplos/etl_vendas.py            pipeline de referência (tags)
pipeorc/
  __init__.py                     exporta as tags; só biblioteca padrão
  config.py                       configuração compartilhada por CLI e servidor
  doctor.py                       diagnóstico de ambiente (Python, dados, porta, Docker)
  i18n/                           catálogo de textos pt-BR (API, servidor, CLI)
  ir/                             IR v0.1 em Pydantic: modelos, canônico + hash, YAML, erros pt-BR
  sdk/
    tags.py, errors.py, messages.py   tags e modo de construção (só biblioteca padrão)
    build.py                      IR validada a partir de uma função @pipeline
    discovery.py                  `python -m pipeorc.sdk.discovery` (sempre em subprocesso)
    client.py                     cliente HTTP da API + parser SSE
  runner/                         `python -m pipeorc.runner <dir>` (só biblioteca padrão)
  server/
    main.py, __main__.py          FastAPI, ciclo de vida, interface estática
    api/                          v1: health, info, pipelines, runs, events, ir; erros únicos
    engine/                       run manager, DAG, estados, parâmetros
    executors/                    contrato Executor + executor Local
    events/                       bus em memória com replay + SSE com heartbeat
    storage/                      SQLAlchemy 2, Alembic (0001), repositório
    bootstrap.py, security.py     init (token, padrões) e autenticação Bearer
  cli/                            Typer: main (só API) + local_ops (init/server)
web/                              interface React (ver seção 5)
scripts/check.ps1|.sh, coverage_floors.py
tests/ unit | integration | equivalence | e2e
```

## 2. Decisões tomadas durante a implementação

| # | Decisão | Motivo | Contrato afetado |
|---|---|---|---|
| I-1 | `pipeorc/__init__.py`, `sdk/tags.py` e `runner/` usam **só biblioteca padrão** (teste de fronteira S0-03) | O runner executa o código do usuário, que faz `from pipeorc import step`. Na Sprint 1 o pacote é montado em qualquer imagem Docker sem instalar nada (ADR-0009). | Nenhum |
| I-2 | Configuração em `pipeorc/config.py`, reexportada por `pipeorc/server/config.py` | A CLI precisa de endereço e token sem importar o servidor (fronteira A2) | Nenhum |
| I-3 | Parâmetros da pipeline na IR (`pipeline.params`, `${param:nome}`) | Exigido por S0-15 | **ADR-0005, Emenda 1 — em validação** |
| I-4 | Retries com backoff exponencial e timeout por tarefa já funcionam | Baixo custo no Engine; a Sprint 2 completa (timeout de run, cancelamento, limites, testes de carga) | Nenhum |
| I-5 | Tarefa Docker é recusada na criação do run (409 `executor_unavailable`) | Evita run que falha no meio; antecipa parte de S1-11 | Nenhum |
| I-6 | `${secret:nome}` falha a tentativa com mensagem "segredos chegam na Sprint 2" | Nunca enviar a referência crua para o código do usuário | Nenhum |
| I-7 | Saída não serializável vira artefato `pickle` com referência em `outputs.json`; o runner resolve a referência como entrada da tarefa seguinte | Permite passar objetos Python entre passos locais | ADR-0009 (já previsto) |
| I-8 | A CLI pede replay dos eventos do run (`Last-Event-ID: 0`) | Sem isso, `--watch` perdia as primeiras transições | Nenhum |
| I-9 | A interface recebe o token pelo fragmento `#token=` aberto por `pipeorc ui` e o guarda no `localStorage` | O fragmento não vai ao servidor nem aos logs; a interface é local | ADR-0008 (detalhe de cliente) |
| I-10 | `POST /pipelines:register` com IR inválida responde 422 `ir_invalid` com detalhes em pt-BR por campo | Erros acionáveis para o construtor (Sprint 3) | Nenhum |
| I-11 | `POST /runs` aceita `trigger` = `manual` (interface e CLI) ou `api` (padrão para integrações) | A coluna "Gatilho" precisa distinguir pessoa de integração | Aditivo na API v1 |
| I-12 | Interface estática resolvida a cada requisição, só dentro da pasta `static` | Novo build aparece sem reiniciar o servidor; sem acesso a arquivos fora da pasta | Nenhum |
| I-13 | Grafo: todas as origens na primeira coluna (nó invisível de início no dagre) | A leitura da esquerda para a direita deve seguir a execução real | Nenhum |
| I-14 | Traceback de tarefa começa no código do usuário | Mensagens acionáveis (DoD D7) | Nenhum |

## 3. Dependências (Python 3.14 na máquina de referência; mínimo 3.12)

| Pacote | Versão instalada | Uso |
|---|---|---|
| pydantic | 2.14.4 | IR, contratos da API |
| fastapi / uvicorn | 0.165.0 / 0.54.0 | API, servidor |
| sqlalchemy / alembic | 2.1.9 / 1.20.1 | persistência, migrações |
| httpx | 0.28.1 | cliente da API (CLI) |
| typer (+ rich) | 0.29.2 | CLI |
| pyyaml, tomli-w | 6.0.4, — | YAML da IR, config.toml |
| dev: pytest 9.2, pytest-asyncio, pytest-cov, ruff, mypy, jsonschema, pytest-playwright | — | qualidade |

O `pyproject.toml` declara faixas mínimas; `requirements-dev.lock` fixa as versões exatas do ambiente verificado (ver débito D-3). A interface fixa versões exatas em `web/package.json` e `web/package-lock.json`: react 18.3.1, react-router-dom 7.18.6, @tanstack/react-query 5.108.4, @xyflow/react 12.12.1, @dagrejs/dagre 3.1.3, typescript 5.9.3, vite 7.3.8, vitest 3.2.7.

## 3.1 Instalação (S0-04, risco K5)

| Medida | Valor |
|---|---|
| `pipx install` em ambiente isolado | 49 s |
| Ambiente criado pelo pipx | 66 MB |
| Wheel `pipeorc-0.1.0-py3-none-any.whl` (com a interface) | 243 KB |
| Pré-requisito | Python 3.12+ já instalado (o instalador sem Python prévio é da Sprint 5) |

## 4. Revisão de código (DoD D8)

| Item da lista de verificação | Situação |
|---|---|
| Nenhum cliente importa o servidor nem toca no banco | ✔ teste `test_boundaries.py` + `test_cli_talks_only_through_api` |
| Nenhum código do usuário roda no processo do servidor | ✔ descoberta em subprocesso (S0-16), execução pelo runner (S0-31) |
| Toda rota tem autenticação, erro único e aparece na OpenAPI | ✔ `test_server.py` |
| Toda entidade tem migração e `project_id` quando é recurso de projeto | ✔ migração 0001; pipelines com `project_id`; runs herdam pela pipeline |
| `${secret:}` nunca chega a `task.json`, logs ou API | ✔ ainda não resolvido (I-6); a resolução real é da Sprint 2 |
| Dependências novas justificadas | ✔ seção 3 |
| Nomes seguem o glossário | ✔ |

## 5. Interface web

| Página | Conteúdo |
|---|---|
| Conectar | Pede o token quando não há um guardado; `pipeorc ui` abre já autenticado |
| Pipelines | Nome, descrição, versão, agendamento, último run e botão "Executar" |
| Detalhe da pipeline | Grafo somente leitura com cor por tipo, arestas de dados sólidas e rotuladas, de ordem tracejadas, legenda; versões e parâmetros |
| Runs | Tabela com estado, gatilho, início e duração; filtros por pipeline e estado; paginação |
| Detalhe do run | Estado por passo ao vivo (SSE), tentativas, erros e visualizador de logs em tempo real |

O cabeçalho mostra o estado dos executores (Local pronto; Docker com o motivo da indisponibilidade). Todos os textos vêm do catálogo `web/src/i18n/pt-BR.ts`. Resultados de teste em [05-testes/sprint-0.md](../05-testes/sprint-0.md).
