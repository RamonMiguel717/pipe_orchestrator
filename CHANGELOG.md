# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/). Cada sprint tem a sua seção; entradas citam o ID do critério de aceite quando houver.

## [0.1.0] — Sprint 0: esqueleto andante (2026-11-23 a 2026-11-25, gate aprovado em 2026-11-25)

### Adicionado
- Estrutura do monorepo, `pyproject.toml`, `requirements-dev.lock`, scripts `scripts/check.ps1` e `scripts/check.sh` com pisos de cobertura (S0-01, S0-02).
- Testes de fronteira: runner e tags só com biblioteca padrão; CLI e SDK não importam o servidor (S0-03, S0-37).
- IR v0.1 em Pydantic: validação com mensagens em pt-BR, JSON canônico, hash SHA-256, JSON Schema gerado, import/export YAML, parâmetros de pipeline (S0-06 a S0-09, S0-15; ADR-0005, Emenda 1).
- Teste de equivalência tags ≡ blocos (S0-10).
- SDK de tags: `@pipeline`, `@step`, `@test`, `@extract`, `@transform`, `@load`, `@notify`, `@branch`, `@wait`, `@container`; grafo inferido pelo fluxo de dados; `@test` como portão; `wait_for=`; modo de desenvolvimento; avisos de chamada sem tag e passo solto (S0-11 a S0-17).
- Descoberta de pipelines sempre em subprocesso (`python -m pipeorc.sdk.discovery`) (S0-16).
- Servidor FastAPI local em `127.0.0.1`: API v1 com token Bearer, OpenAPI 3.1, formato único de erro, SSE de eventos e de logs, SQLite em WAL com Alembic (S0-18 a S0-26).
- Engine: DAG com paralelismo, falha pula dependentes, retries com backoff, timeout por tarefa, recuperação de runs órfãos após reinício (S0-29 a S0-33).
- Runner `python -m pipeorc.runner` com código `module` e `inline`, artefatos `pickle` entre passos e traceback a partir do código do usuário (S0-27).
- Executor Local em subprocesso com logs em streaming e timeout (S0-28).
- CLI `pipeorc`: `init`, `server start/stop/status`, `doctor`, `register`, `pipelines`, `show`, `run --watch --param`, `runs`, `logs --follow`, `ui`, `ir schema`, `export`, `import` (S0-34 a S0-36).
- Interface web React em pt-BR: conexão por token, pipelines, grafo com cores por tipo e arestas de dados e de ordem, runs, detalhe ao vivo com logs (S0-38 a S0-42).
- Campo `trigger` em `POST /runs` (`manual` ou `api`).
- Instalação por `pipx` verificada em ambiente isolado (S0-04).
