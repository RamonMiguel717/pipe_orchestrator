# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/). Cada sprint tem a sua seção; entradas citam o ID do critério de aceite quando houver.

## [Não lançado]

### Adicionado
- `pipeorc-menu.cmd`: menu para testes rápidos no Windows (abrir a interface, registrar e rodar pipelines, diagnóstico, reiniciar, atualizar o pipeorc). Pedido do PO no gate da Sprint 1.

### Alterado
- `.gitattributes` mantém `*.cmd` com CRLF; `.gitignore` ignora os arquivos `.coverage.*` de cada processo.

## [0.3.0] — Sprint 1: executor Docker (2026-12-06, gate aprovado em 2026-12-06)

Feita depois da Sprint 2, quando o Docker Desktop foi instalado (pendência A1 resolvida em 2026-12-06).

### Adicionado
- Executor Docker: passo com `docker="imagem"` roda em contêiner com o runner montado, sem instalar nada do produto na imagem; diretório da tentativa em `/work`, projeto em `/work/project`, artefatos de outras tarefas em `/pipeorc/run` (S1-02, S1-03).
- Download automático da imagem ausente, com progresso no evento `pull.progress`, no `run --watch` e na página do run (S1-04).
- Logs do contêiner em tempo real, cada linha com o horário em que foi escrita (S1-05); só o `env` da IR e os segredos chegam ao contêiner (S1-06, ressalva S2-12).
- Tempo limite, cancelamento e remoção do contêiner em qualquer resultado; `keep_failed_containers` mantém os que falharam (S1-07).
- Limites de memória e CPU por contêiner (`[executor.docker]`, padrão 1 GB e 1 CPU); estouro de memória falha o passo com motivo claro sem afetar o servidor (S1-08, ressalva S0-31).
- Rótulos nos contêineres; `pipeorc doctor` lista os esquecidos e `--clean` remove (S1-09).
- Tipo `container` (`@container(image=, command=)`): texto roda como num terminal, lista roda direto (S1-10).
- Run com passo Docker e o Docker parado falha antes de começar, com a mensagem do `doctor` (S1-11).
- Indicador do Docker no cabeçalho da interface, com o motivo quando não está pronto (S1-12).
- Testes `docker` com Docker real, que pulam com motivo sem ele; teste de contrato comum aos executores Local e Docker (S1-13 a S1-15).
- Exemplo `exemplos/etl_docker.py`.
- `requirements.lock` (execução) e `requirements-dev.lock` (desenvolvimento) com hashes, gerados com `pip-tools` (D-3).

### Alterado
- O SDK do Docker (`docker`) passou a ser dependência do produto.
- A cobertura passa a medir o código que roda em subprocesso (D-6).
- O indicador de executores consulta o servidor a cada 30 s.

### Corrigido
- O `doctor` não detectava o Docker Desktop instalado por usuário e desistia do Docker após 5 s, cedo demais para um Docker Desktop em economia de recursos.
- Executor Local: transporte do subprocesso fechado ao fim, contra o aviso do asyncio no Windows (D-8).

## [0.2.0] — Sprint 2: agendamento, confiabilidade e segredos (2026-11-25 a 2026-11-30, gate aprovado em 2026-11-30)

Antecipada antes da Sprint 1 por decisão do PO (Docker ainda não instalado).

### Adicionado
- Agendamentos cron com fuso: API `/schedules` (CRUD, prévia dos próximos disparos), CLI `pipeorc schedules`, interface; `schedule=` na tag `@pipeline` cria o agendamento habilitado (S2-01, S2-02).
- Agendador com tique configurável, políticas de disparos perdidos (`skip`, `run_once`, `run_all`) e de sobreposição (`skip`, `queue`) (S2-03 a S2-05).
- Limite de runs simultâneos por pipeline (`PATCH /pipelines/{ref}`, `pipeorc configure`) e limites globais respeitados sob carga (S2-05, S2-09).
- Retries com backoff exponencial configurável e estado `RETRY_WAIT` visível; tempo limite por run (S2-06, S2-07).
- Cancelamento de runs: `POST /runs/{id}:cancel`, `pipeorc runs cancel`, botão na interface (S2-08).
- Recuperação após reinício: runs interrompidos marcados com o motivo, runs na fila reenviados (S2-10).
- Cofre de segredos com Fernet: `pipeorc secrets`, `/secrets`, `secret("NOME")` no SDK; valor só por variável de ambiente e mascarado nos logs; run com segredo inexistente falha antes de começar (S2-11 a S2-14).
- Tokens da API: `pipeorc token create/list/revoke/reset`, `/tokens` (S2-15).
- Histórico por período (`since`/`until` na API, CLI e interface) e retenção com `pipeorc runs prune` e `[retention]` automática (S2-16, S2-17).
- Campo `trigger` com o valor `schedule` para runs do agendador.
- `.gitattributes` mantendo `*.sh` com quebra de linha LF.
- `GET /events?pipeline=` aceita o nome da pipeline, além do id.

### Alterado
- A roda do mouse sobre o grafo rola a página em vez de mover o grafo; mover é por arraste e o zoom, pelos botões.
- A CLI, ao receber 401, diz que o token foi recusado e indica `pipeorc token reset`.
- A duração de um run que nunca começou aparece como "—", em vez do tempo que ele passou na fila.

### Corrigido
- Com `keep_failed_workdirs = false`, artefatos de tarefas bem-sucedidas eram apagados antes de a tarefa seguinte lê-los.
- `pipeorc init` falharia ao encontrar um token revogado no `config.toml`.
- Encerrar o servidor deixava processos de tarefas órfãos.
- O runner aproveitava `PIPEORC_WORKDIR`, `PIPEORC_TASK_ID` e `PIPEORC_ARTIFACTS` herdados do ambiente, e a tarefa podia enxergar o diretório de outra tentativa.
- `secret("NOME")` no corpo da `@pipeline` gerava o aviso falso de "chamada a função sem tag" no registro.
- Ao entrar na fila para uma nova tentativa, a tarefa ainda exibia o erro da tentativa anterior.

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
