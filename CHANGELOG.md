# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/). Cada sprint tem a sua seção; entradas citam o ID do critério de aceite quando houver.

## [Não lançado]

## [0.5.0] — Sprint 4: operação e extensibilidade (2026-12-08, gate aprovado com ressalva em 2026-12-08)

### Adicionado
- **Visão geral** (`/overview`), primeiro item do menu e página inicial: taxa de sucesso, duração p50/p95, fila e último run por pipeline, e os 10 últimos runs com falha; o detalhe da pipeline ganha o mesmo quadro. API: `GET /api/v1/pipelines/<nome>/metrics` e `GET /api/v1/metrics` (S4-01).
- **Alertas de falha** por e-mail (SMTP) e webhook, configurados por pipeline na interface, na CLI (`pipeorc alerts`) e na API; o alerta traz o passo que falhou, o erro, o fim do log e o link do run; cada envio fica registrado no run e falha no envio não afeta o run; botão e comando para testar (S4-02, S4-03). Configuração `[alerts.smtp]` e `[server] public_url`.
- **Plugins** por entry points (`pipeorc.action_types`, `pipeorc.executors`, `pipeorc.connectors`, `pipeorc.alerts`): plugin com erro ou versão incompatível fica de fora e aparece em `/info` e no `doctor`; contratos em `pipeorc.plugins` e teste de conformidade em `pipeorc.plugins.testing`; tipos de plugin na paleta do construtor (`GET /api/v1/action-types`) e como tag (`from pipeorc.tags import exemplo`); `pipeorc.connect()` (S4-04 a S4-07).
- Plugin de exemplo em `exemplos/plugin-exemplo/` com o tipo `exemplo.sql` e guia passo a passo (S4-06).
- **`branch`** decide os ramos pelo retorno (nome, lista, `None` ou `True`/`False` com `on_true`/`on_false`); ramos não escolhidos ficam pulados e esmaecidos na interface; junção roda com `None` do ramo pulado (S4-08).
- **`wait`** verifica a condição a cada intervalo, numa tentativa só, até devolver verdadeiro ou estourar a espera máxima (`@wait(interval=, max_wait=)`); estado "Aguardando condição" com a próxima verificação (S4-09).
- Construtor: propriedades de `wait` (Intervalo, Espera máxima) e `branch` (Se verdadeiro, Se falso), sem o aviso "semântica na Sprint 4" (S4-10).
- **Gatilhos:** webhook de entrada `POST /api/v1/hooks/<pipeline>/<token>` com parâmetros no corpo, e "ao concluir outra pipeline" (com sucesso ou qualquer término), pela interface, pela CLI (`pipeorc triggers`) e pela API; o run mostra qual run o disparou (S4-11).
- Hora da próxima tentativa em `RETRY_WAIT` na API e na interface (D-10).

### Alterado
- A pipeline nova abre em `/builder`; `/builder/<nome>` serve só às existentes, inclusive uma chamada `new` (D-24).
- `pipeorc logs <run> --follow` sem passo segue todos ao mesmo tempo, com o nome do passo no início da linha (D-2).
- Campo desligado no construtor tem cor e cursor de desligado (D-25).
- `prettier` 3.10.2 fixo na interface e conferido no `check` (D-26).
- O comando `pipeorc` aponta para `pipeorc.cli.main:main`; instalações existentes precisam reinstalar o pacote (a operação Atualizar já faz isso).

### Corrigido
- `pipeorc ... | more` fechado antes do fim não mostra mais traceback, inclusive no Windows (D-1).
- O token do servidor de teste não aparece mais nas mensagens de erro dos testes (D-27).
- O erro de um passo, na página do run e nos alertas, é a exceção do código (ex.: `ConnectionError: a API não respondeu`), com segredos mascarados, e não mais só o código de saída.
- Linhas de log acompanhadas ao vivo, na interface e em `pipeorc logs --follow`, trazem a hora no começo, como as já gravadas.
- Parâmetro longo não alarga mais a página do run; o motivo de um ramo pulado aparece em cinza, não como erro.

## [0.4.0] — Sprint 3: construtor de blocos (2026-12-07 a 2026-12-08, gate aprovado com ressalva em 2026-12-08)

Inclui também o trabalho fora de sprint feito entre as Sprints 1 e 3 a pedido do PO (página Operação, Guia do usuário, exclusão de pipeline). Ressalva do gate: a variante Docker do S3-13 não rodou (Docker Desktop travado) e vai para a Sprint 4.

### Adicionado
- **Sprint 3 — construtor de blocos:**
  - Construtor na interface (`/builder/new`, `/builder/<nome>`): paleta com ícone, cor e modelo de código por tipo (S3-01); nome, descrição, agendamento, adicionar, renomear, remover, desfazer/refazer até 50 passos e aviso ao sair sem salvar (S3-02); editor Monaco local, sem CDN, com realce de Python e portas tiradas da assinatura (S3-03); ligações de dados por arraste ou pelas propriedades, ligação de ordem tracejada e portão automático depois de um teste (S3-04); propriedades de tentativas, tempo limite, executor e valores (S3-05); lista de problemas apontando o bloco (S3-06).
  - `POST /api/v1/pipelines:validate`: confere uma IR sem salvar, com os erros no formato único (S3-07).
  - Salvar pelo mesmo registro das tags, com versões e comparação entre duas delas; `GET /api/v1/pipelines/<nome>/diff?from=&to=` (S3-08).
  - Executar a partir do construtor, com a cor de cada bloco em tempo real e o log do bloco selecionado (S3-09).
  - Pipeline de tags como blocos somente leitura, com o código do arquivo (`GET /api/v1/pipelines/<nome>/versions/<n>/code`) e "Exportar IR/YAML" (S3-10).
  - Código inline: erro de sintaxe com a linha, limite de 64 KB por bloco e 100 blocos por pipeline (S3-11); nome usado por outra origem responde 409 (DoR-7).
  - Equivalência tags ≡ construtor com três pipelines de referência, inclusive pelo modelo da interface (S3-12).
  - `pipeorc doctor` confere se as pastas estão compartilhadas com o Docker Desktop quando ele roda sem WSL2 (D-22).
- Guia do usuário ([docs/07-entrega-final/guia-do-usuario.md](docs/07-entrega-final/guia-do-usuario.md)): como o sistema funciona, tutorial completo da primeira pipeline (escrever, testar sem servidor, registrar, executar, ver o portão do `@test`), como atualizar e incluir pipelines, segredos, parâmetros, agendamentos, investigação de falhas, exclusão de pipelines, problemas comuns e limitações atuais. Cada comando e trecho de código do tutorial foi executado num servidor de teste.
- `pipeorc-menu.cmd`: menu para testes rápidos no Windows (abrir a interface, registrar e rodar pipelines, diagnóstico, reiniciar, atualizar o pipeorc). Pedido do PO no gate da Sprint 1.
- Página **Operação** na interface (`/system`): as operações do `pipeorc-menu.cmd` sem sair do navegador. Pedido do PO em 2026-12-07.
  - Registrar ou atualizar uma pipeline pelo caminho do `.py` ou de uma pasta (`POST /api/v1/pipelines:register-file`); a descoberta continua em subprocesso (ADR-0003), e a lista de pipelines passa a devolver o arquivo de origem (`source_path`).
  - Rodar uma pipeline e acompanhar, runs recentes e diagnóstico (`GET /api/v1/system/doctor`, `POST /api/v1/system/doctor:clean`).
  - Reiniciar, atualizar (dependências, pacote e interface) e parar o servidor (`POST /api/v1/system:restart`, `:update`, `:stop`). O servidor encerra a si mesmo de forma limpa; reinício e atualização ficam com um processo separado (`python -m pipeorc.maintenance`), com estado em `maintenance.json` e registro em `maintenance.log`, na pasta de dados.
  - `GET /api/v1/system` informa versão, pasta de dados, runs em andamento e um identificador que muda a cada inicialização (`boot_id`).
- Excluir uma pipeline: botão **Excluir pipeline** no detalhe da pipeline (com confirmação) e comando `pipeorc delete <nome>` (pede confirmação; `--yes` pula). Saem versões, agendamentos, runs e as pastas dos runs; o arquivo `.py` não é tocado. Pedido do PO em 2026-12-07.

### Alterado
- Run que não começa: cada passo pulado mostra só "o run não começou"; o motivo completo aparece uma vez, no run (P-1).
- A CLI mostra horários no fuso da máquina, com o deslocamento, em vez de UTC (D-17).
- O grafo escolhe o arranjo com menos cruzamentos e a altura acompanha o desenho (D-9, D-16).
- Cor do tipo `test` passa a âmbar 700 (`#b45309`) para atingir 3:1 de contraste (S3-14).
- Construtor mais legível: paleta numa faixa acima do desenho, blocos mais estreitos e zoom automático que não desce abaixo de 0,7; em pipelines longas o desenho mantém à vista o bloco selecionado e avisa como ver o resto.
- `pipeorc server stop` pede ao servidor que encerre sozinho (o mesmo pedido do botão Parar) e espera o processo sair; o banco fecha limpo. Só mata o processo se ele não atender, e antes confere que o PID do `server.pid` ainda é do servidor (processo criado antes do arquivo): se o número foi reaproveitado por outro programa, o arquivo é apagado e nada é encerrado. Antes, o comando matava direto a árvore do PID guardado.
- `.gitattributes` mantém `*.cmd` com CRLF; `.gitignore` ignora os arquivos `.coverage.*` de cada processo.

### Corrigido
- A interface não voltava a receber eventos depois de o servidor reiniciar (D-11).
- Rótulos de acessibilidade do grafo em inglês ("Zoom In", "Edge from X to Y"); agora em português.
- Construtor: uma ação sem efeito (o editor sincronizando o mesmo texto, uma propriedade posta no mesmo valor) criava um passo vazio no desfazer.
- `DELETE /api/v1/pipelines/<nome>` dava 500 (`FOREIGN KEY constraint failed`) quando a pipeline tinha runs: o banco apagava as versões antes dos runs que apontam para elas. Agora apaga na ordem certa, remove também as pastas dos runs e responde 409 (`pipeline_busy`) enquanto houver run da pipeline na fila ou em execução.
- Run de uma pipeline cuja pasta ou arquivo mudou de lugar falhava com "erro interno do engine; veja server.log". Agora o run não começa e todos os passos ficam pulados, com "o run não começou: o arquivo da pipeline não foi encontrado: <caminho>. Se ele mudou de lugar, registre de novo". A mesma verificação vale em cada tentativa, para o arquivo que some durante o run.
- `pipeorc register` no Windows, fora do `pipeorc-menu.cmd`: com acento na descrição, num parâmetro ou na mensagem de erro de tag, o comando terminava em `TypeError: the JSON object must be str ... not NoneType`. A descoberta (`python -m pipeorc.sdk.discovery`) agora escreve stdout e stderr sempre em UTF-8, qualquer que seja a codificação do console. Achado ao adaptar a primeira pipeline de fora do repositório (Painel de Análise de Recorrência).
- CLI no Windows com a saída redirecionada (`pipeorc register ... > log.txt`, automação): o "✔" das mensagens derrubava o comando com `UnicodeEncodeError` e um registro de várias pipelines ficava pela metade. Símbolos que a codificação do console não tem agora saem como "?".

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
