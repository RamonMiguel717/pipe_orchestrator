"""Textos em pt-BR da API, do servidor e da CLI."""

MESSAGES: dict[str, str] = {
    # API — erros
    "api.unauthorized": "Token ausente ou inválido. Envie 'Authorization: Bearer <token>'.",
    "api.not_found.pipeline": "Pipeline '{ref}' não encontrada.",
    "api.not_found.version": "Versão {number} da pipeline '{ref}' não encontrada.",
    "api.not_found.run": "Run '{run_id}' não encontrado.",
    "api.not_found.task": "Tarefa '{task_id}' não existe no run '{run_id}'.",
    "api.not_found.attempt": "Tentativa {number} da tarefa '{task_id}' não encontrada.",
    "api.validation": "Dados inválidos. Veja 'details' para o campo e o problema.",
    "api.ir_invalid": "Definição de pipeline inválida. Veja 'details' para o campo e o problema.",
    "api.run.unknown_params": (
        "Parâmetros desconhecidos para a pipeline '{pipeline}': {params}. Aceitos: {accepted}."
    ),
    "api.run.executor_unavailable": "Executor '{kind}' indisponível: {reason}",
    "api.internal": "Erro interno do servidor. Consulte server.log no diretório de dados.",
    "api.bad_cursor": "Cursor de paginação inválido.",
    "api.no_route": "Rota não existe.",
    "ui.not_built": "interface não compilada; rode npm run build em web/",
    "api.export_format": "Formato de exportação inválido: '{fmt}'. Use 'yaml' ou 'json'.",
    "api.not_found.schedule": "Agendamento '{schedule_id}' não encontrado.",
    "api.not_found.secret": "Segredo '{name}' não encontrado.",
    "api.not_found.token": "Token '{token_id}' não encontrado.",
    "api.secret.bad_name": (
        "Nome de segredo inválido: '{name}'. Use letras, números e '_', começando por letra ou '_'."
    ),
    "api.bad_moment": (
        "Valor inválido para '{field}': '{value}'. Use data ISO, ex.: 2026-11-25 ou 2026-11-25T08:00."
    ),
    "api.prune.no_rule": (
        "Informe days ou keep (ou configure [retention] no config.toml) para saber o que remover."
    ),
    # Código dos blocos do construtor (Sprint 3, S3-07 e S3-11)
    "ir.inline.too_big": "bloco '{task}': o código tem {kb} KB; o limite é {limit} KB por bloco",
    "ir.inline.syntax": "bloco '{task}', linha {line}: erro de sintaxe ({msg})",
    "ir.inline.no_function": "bloco '{task}': o código precisa definir a função {name}(...) no nível de cima",
    "ir.inline.varargs": "bloco '{task}': *args e **kwargs não são aceitos; declare cada entrada pelo nome",
    "ir.inline.port_unbound": (
        "bloco '{task}': a entrada '{param}' não tem ligação, valor nas propriedades nem valor padrão"
    ),
    "ir.inline.unknown_port": "bloco '{task}': '{param}' não é parâmetro da função do bloco",
    "ir.inline.too_many": "a pipeline tem {count} blocos; o limite é {limit}",
    "api.pipeline.origin_conflict.tags": (
        "Já existe uma pipeline '{name}' vinda de código (tags). "
        "Escolha outro nome ou exclua a pipeline antes."
    ),
    "api.pipeline.origin_conflict.builder": (
        "Já existe uma pipeline '{name}' criada no construtor. Escolha outro nome ou exclua a pipeline antes."
    ),
    "api.validate.ok": "Pipeline válida.",
    "api.code.container": "Bloco de contêiner: não tem código Python.",
    "api.code.missing": "O arquivo {path} não existe mais (a pasta foi movida, renomeada ou apagada).",
    "api.code.too_big": "O arquivo {path} é grande demais para mostrar.",
    "api.code.unreadable": "Não foi possível ler {path}: {reason}",
    "api.code.no_function": "A função {name} não está mais no arquivo.",
    "api.pipeline.delete_busy": (
        "A pipeline '{name}' tem {count} run(s) na fila ou em execução. "
        "Cancele ou espere terminar antes de excluir."
    ),
    "api.run.already_finished": "O run '{run_id}' já terminou ({state}); não há o que cancelar.",
    # Registro por caminho de arquivo (interface)
    "api.register_file.relative": (
        "Informe o caminho completo do arquivo .py ou da pasta, desde a unidade (ex.: C:/projetos/etl.py)."
    ),
    "api.register_file.missing": "Arquivo ou pasta não encontrado nesta máquina: {path}",
    "api.register_file.not_python": "Não é um arquivo .py nem uma pasta: {path}",
    "api.register_file.empty_dir": "Nenhum arquivo .py na pasta {path}",
    "api.register_file.tags": "Erro nas tags de {path}",
    "api.register_file.import": "Não foi possível importar {path}",
    "api.register_file.timeout": "A importação de {path} demorou demais e foi interrompida",
    "api.register_file.none": "Nenhuma pipeline com @pipeline encontrada em {path}",
    # Operação do servidor pela API (/system)
    "system.not_controllable": (
        "Este servidor não aceita parar nem reiniciar pela API: não foi iniciado pelo pipeorc "
        "(server start ou python -m pipeorc.server)."
    ),
    "system.maintenance_running": "Já há uma operação de manutenção em andamento; espere ela terminar.",
    "system.update_unavailable": (
        "A atualização por aqui só existe quando o pipeorc roda da pasta do código-fonte (instalação "
        "editável). Instalado por pipx, atualize pelo pipx."
    ),
    "system.spawn_failed": "Não foi possível iniciar a operação: {reason}",
    "maintenance.interrupted": "A operação foi interrompida antes de terminar. Veja o registro.",
    "maintenance.waiting_stop": "Esperando o servidor encerrar...",
    "maintenance.forcing_stop": "O servidor não saiu sozinho; encerrando à força.",
    "maintenance.starting": "Ligando o servidor...",
    "maintenance.step.deps": "Dependências Python (arquivo de travas)...",
    "maintenance.step.package": "Pacote pipeorc (modo editável)...",
    "maintenance.step.ui_deps": "Dependências da interface (npm ci)...",
    "maintenance.step.ui_build": "Refazendo a interface (npm run build)...",
    "maintenance.step_failed": "O comando terminou com código {code}.",
    "maintenance.step_timeout": "O comando passou de {minutes} min e foi interrompido.",
    "maintenance.no_node": "Node.js não encontrado: a interface não foi refeita.",
    "maintenance.not_back": (
        "O servidor não voltou a responder. Veja server.out.log em {home} e ligue-o com "
        "pipeorc-menu.cmd ou: pipeorc server start --detach"
    ),
    "maintenance.update_failed": (
        "A atualização falhou em: {step} O servidor foi religado com o que já estava instalado."
    ),
    "maintenance.done.restart": "Servidor reiniciado.",
    "maintenance.done.update": "pipeorc atualizado e servidor reiniciado.",
    "maintenance.done.stop": "Servidor parado a pedido (botão Parar da interface ou `pipeorc server stop`).",
    "maintenance.crashed": "A operação falhou por um erro inesperado. Veja o registro.",
    # Agendamentos
    "schedule.bad_cron": (
        "Expressão cron inválida: '{cron}'. Use 5 campos (minuto hora dia mês dia-da-semana), "
        "ex.: '0 6 * * *' para todo dia às 06:00."
    ),
    "schedule.bad_tz": (
        "Fuso horário desconhecido: '{tz}'. Use um nome IANA, ex.: America/Sao_Paulo, ou 'local'."
    ),
    "schedule.bad_missed": "Política de disparos perdidos inválida: '{value}'. Aceitas: {accepted}.",
    "schedule.bad_overlap": "Política de sobreposição inválida: '{value}'. Aceitas: {accepted}.",
    "api.type_not_installed": (
        "o passo '{task}' usa o tipo '{type}', que não está instalado neste servidor. "
        "Instale o plugin (pipx inject pipeorc <pacote>) e reinicie o servidor"
    ),
    "api.executor_not_installed": (
        "o passo '{task}' usa o executor '{kind}', que não está instalado neste servidor. "
        "Instale o plugin (pipx inject pipeorc <pacote>) e reinicie o servidor"
    ),
    # Engine
    "engine.skipped_dependency": "pulada: a dependência '{dep}' terminou em {state}",
    "engine.timeout": "tempo limite de {seconds}s excedido",
    "engine.exit_code": "a tarefa terminou com código de saída {code}",
    "engine.protocol_error": "erro de protocolo do runner (código 2); veja o log",
    "engine.secret_missing_one": "o segredo '{name}' não existe; crie com: pipeorc secrets set {name}",
    "engine.secrets_missing": (
        "o run não começou: segredo(s) inexistente(s): {names}. Crie com: pipeorc secrets set <NOME>"
    ),
    "engine.cancelled": "cancelado a pedido",
    "engine.run_timeout": "tempo limite do run ({seconds}s) excedido",
    "engine.internal_error": "erro interno do engine; veja server.log",
    "engine.tasks_failed": "tarefa(s) com falha: {tasks}",
    "engine.interrupted": "run interrompido",
    "engine.shutdown": "o servidor foi encerrado durante o run",
    "engine.param_missing": "o parâmetro '{param}' referencia ${{param:{name}}}, que a pipeline não define",
    "engine.server_restart": "o servidor foi reiniciado enquanto o run estava em execução",
    "engine.outputs_unreadable": "não foi possível ler outputs.json da tarefa a montante '{dep}'",
    "engine.executor_unavailable": "o run não começou: executor {kind} indisponível. {reason}",
    "engine.code_missing": (
        "o arquivo da pipeline não foi encontrado: {path}. "
        "Se ele mudou de lugar, registre de novo: pipeorc register <caminho novo>"
    ),
    "engine.not_started": "o run não começou (motivo no run)",
    "engine.code_missing_start": "o run não começou: {reason}",
    "engine.executor_missing": "o run não começou: o executor '{kind}' não está configurado neste servidor",
    "engine.skipped_branch": "ramo não escolhido por '{branch}'",
    "engine.branch_needs_config": (
        "o branch devolveu {value}, mas não tem on_true/on_false para saber qual ramo segue. "
        "Use @branch(on_true='passo', on_false='outro') ou devolva o nome do passo"
    ),
    "engine.branch_bad_value": (
        "o branch precisa devolver o nome de um passo, uma lista de nomes, None ou um booleano; "
        "devolveu {got}"
    ),
    "engine.branch_unknown": "o ramo '{name}' não depende de '{branch}'. Dependentes diretos: {deps}",
    "engine.wait_check": "— verificação {n} às {time} —",
    "engine.wait_timeout": "a condição não foi atendida em {limit}; {checks} verificação(ões)",
    "engine.type_missing": (
        "o run não começou: o tipo '{type}' não está instalado neste servidor. "
        "Instale o plugin (pipx inject pipeorc <pacote>) e reinicie o servidor"
    ),
    "engine.plugin_hook_failed": "o plugin do tipo '{type}' falhou antes do passo: {error}",
    # Executor Docker (Sprint 1)
    "docker.no_response": (
        "O Docker não respondeu: o Docker Desktop pode estar iniciando ou travado. "
        "Espere um pouco; se continuar, reinicie o Docker Desktop."
    ),
    "docker.sharing_ok": (
        "Docker Desktop sem WSL2: as pastas usadas pelo pipeorc estão compartilhadas com o Docker."
    ),
    "docker.sharing_missing": (
        "Docker Desktop sem WSL2: estas pastas não estão compartilhadas com o Docker: {paths}. "
        "Sem isso, o Docker Desktop pergunta a cada run, e responder 'No' faz o passo falhar. "
        "No Docker Desktop, abra Settings > Resources > File sharing, adicione as pastas "
        "(ou uma pasta acima delas, como C:\\Users\\<você>) e clique em Apply & restart."
    ),
    "docker.ready": "Docker disponível (servidor {version}, {os}).",
    "docker.pulling": "Baixando a imagem {image}...",
    "docker.pulled": "Imagem {image} baixada em {seconds} s.",
    "docker.pull_failed": "não foi possível baixar a imagem {image}: {reason}",
    "docker.starting": "Iniciando o contêiner {name} (imagem {image}).",
    "docker.create_failed": "não foi possível criar o contêiner: {reason}",
    "docker.lost": "a conexão com o Docker caiu durante o passo: {reason}",
    "docker.oom": "o contêiner excedeu o limite de memória ({memory}) e foi encerrado",
    "docker.kept": "Contêiner mantido para depuração: {name}. Para remover: pipeorc doctor --clean",
    "docker.bad_command": "o passo '{task}' precisa de um comando: texto ou lista de textos",
    "docker.secret_in_command": (
        "o comando do passo '{task}' usa ${{secret:...}}. Em contêiner, segredos chegam só por variável "
        "de ambiente: use env={{'NOME': '${{secret:NOME}}'}} e leia $NOME no comando"
    ),
    "docker.orphans_none": "Nenhum contêiner esquecido pelo pipeorc.",
    "docker.orphans_found": "{count} contêiner(es) do pipeorc sem run ativo:",
    "docker.orphans_hint": "Para remover: pipeorc doctor --clean",
    "docker.orphans_removed": "{count} contêiner(es) removido(s).",
    "docker.orphans_confirm": "Remover {count} contêiner(es)?",
    # Servidor
    "server.started": "Servidor em http://{host}:{port}  (API: /api/v1, docs: /api/docs)",
    "server.migrations": "Aplicando migrações do banco...",
    "server.stale_containers": "{count} contêiner(es) de um servidor anterior foram removidos.",
    "server.recovered": "{count} run(s) em execução antes do reinício foram marcados como FAILED.",
    # Init
    "init.created": "Diretório de dados criado em {home}",
    "init.exists": "Diretório de dados já existe em {home}; nada foi sobrescrito.",
    "init.token": "Token da API (guarde-o; ele também está em {config}):\n  {token}",
    "init.sync_warning": (
        "Atenção: {home} está dentro de uma pasta sincronizada (OneDrive/Dropbox). Isso pode corromper o "
        "banco. Prefira definir PIPEORC_HOME para outro lugar."
    ),
    # CLI — ajuda e opções
    "cli.help": (
        "Orquestrador de pipelines local-first: tags no código, execução local ou em Docker, API aberta."
    ),
    "cli.server.help": "Inicia, para e consulta o servidor local.",
    "cli.ir.help": "Utilidades da definição de pipeline (IR).",
    "cli.opt.home": "Diretório de dados (padrão: PIPEORC_HOME ou o padrão do sistema).",
    "cli.opt.json": "Saída em JSON.",
    "cli.opt.server": "URL do servidor (padrão: a do config.toml).",
    "cli.opt.token": "Token da API (padrão: o do config.toml).",
    "cli.opt.version": "Mostra a versão e sai.",
    "cli.server.detach": "Roda em segundo plano e grava o PID.",
    "cli.register.paths": "Arquivos .py (ou pastas) com pipelines marcadas por tags.",
    "cli.run.param": "Parâmetro da pipeline no formato chave=valor (valor em JSON quando possível).",
    "cli.run.watch": "Acompanha estados e logs até o fim.",
    # CLI — mensagens
    "cli.err.no_server": (
        "Não foi possível falar com o servidor. Ele está rodando? Tente: pipeorc server start"
    ),
    "cli.err.unauthorized": (
        "O servidor recusou o token (ausente, inválido ou revogado). "
        "Para gerar um token novo para a CLI desta máquina: pipeorc token reset"
    ),
    "cli.err.not_initialized": "Diretório de dados não inicializado em {home}. Rode: pipeorc init",
    "cli.doctor.title": "Diagnóstico",
    "cli.doctor.server_up": "Servidor respondendo em {url} (versão {version})",
    "cli.doctor.server_down": "Servidor não está respondendo em {url}",
    "cli.doctor.token_ok": "Token da API presente no config.toml",
    "cli.doctor.token_missing": "Token da API ausente; rode: pipeorc init",
    "cli.doctor.clean": "Remove os contêineres do pipeorc sem run ativo.",
    "cli.doctor.yes": "Não pede confirmação.",
    "cli.watch.pull_progress": "baixando a imagem {image}: {percent}%",
    "cli.watch.pull_failed": "falha ao baixar a imagem {image}: {error}",
    "cli.ui.opening": "Abrindo a interface em {url}",
    "cli.server.already": "O servidor já está respondendo em {url}",
    "cli.server.starting": "Iniciando o servidor em {url} (Ctrl+C para parar)",
    "cli.server.started_detached": "Servidor iniciado em segundo plano em {url} (PID {pid})",
    "cli.server.stopped": "Servidor parado.",
    "cli.server.no_pid": "Nenhum servidor em segundo plano registrado (sem arquivo de PID).",
    "cli.server.stale_pid": (
        "O arquivo de PID era de um servidor que não existe mais: foi apagado, sem encerrar processo algum."
    ),
    "cli.server.still_running": (
        "Há um servidor respondendo em {url}, mas não foi iniciado com --detach por esta CLI."
    ),
    "cli.register.missing": "Arquivo não encontrado: {path}",
    "cli.register.tag_error": "Erro nas tags de {path}:\n  {detail}",
    "cli.register.import_error": "Não foi possível importar {path}:\n{detail}",
    "cli.register.warning": "aviso: {text}",
    "cli.register.created": "✔ {name} registrada como versão {version} (de {file})",
    "cli.register.unchanged": "= {name} sem mudanças; continua na versão {version} (de {file})",
    "cli.register.diff": "  mudanças: adicionadas {added}, removidas {removed}, alteradas {changed}",
    "cli.register.none": "Nenhuma pipeline com @pipeline encontrada.",
    "cli.pipelines.empty": "Nenhuma pipeline registrada. Use: pipeorc register <arquivo.py>",
    "cli.pipelines.title": "Pipelines",
    "cli.show.schedule": "agendamento: {cron}",
    "cli.show.params": "parâmetros: {params}",
    "cli.show.tasks": "Tarefas (dependências inferidas)",
    "cli.show.versions": "versões: {numbers}",
    "cli.run.bad_param": "Parâmetro inválido '{item}'; use chave=valor",
    "cli.run.created": "Run {run_id} criado para {name}. Acompanhe com: pipeorc logs {run_id} --follow",
    "cli.run.watching": "Run {run_id} de {name} — acompanhando...",
    "cli.run.finished": "Run terminou em {state} ({run_id})",
    "cli.run.detached": "Acompanhamento interrompido; o run {run_id} continua no servidor.",
    "cli.runs.title": "Runs recentes",
    "cli.runs.more": "há mais resultados; próximo cursor: {cursor}",
    "cli.logs.no_attempts": "{task}: sem tentativas (estado {state})",
    "cli.export.saved": "Definição salva em {path}",
    "cli.import.invalid": "Definição inválida em {path}:",
    # CLI — Sprint 2
    "cli.runs.help": "Lista, cancela e limpa runs.",
    "cli.runs.since": "Só runs criados a partir desta data (ISO, ex.: 2026-11-25).",
    "cli.runs.until": "Só runs criados antes desta data (ISO).",
    "cli.runs.cancelled": "Run {run_id} cancelado (estava na fila).",
    "cli.runs.cancel_requested": (
        "Cancelamento do run {run_id} solicitado; as tarefas em andamento serão interrompidas."
    ),
    "cli.prune.days": "Remove runs terminados há mais de N dias.",
    "cli.prune.keep": "Mantém só os N runs mais recentes de cada pipeline.",
    "cli.prune.dry_run": "Só mostra o que seria removido.",
    "cli.prune.would": "Seriam removidos {count} run(s), liberando {size}. Nada foi apagado (--dry-run).",
    "cli.prune.done": "{count} run(s) removido(s), {size} liberados.",
    "cli.configure.max_parallel": "Quantos runs desta pipeline podem rodar ao mesmo tempo (padrão 1).",
    "cli.configure.nothing": "Nada para ajustar. Use, por exemplo: --max-parallel-runs 2",
    "cli.configure.done": "{name}: até {max_parallel_runs} run(s) simultâneo(s).",
    "cli.schedules.help": "Cria, lista, habilita, desabilita e remove agendamentos cron.",
    "cli.schedules.empty": 'Nenhum agendamento. Crie com: pipeorc schedules add <pipeline> "0 6 * * *"',
    "cli.schedules.title": "Agendamentos",
    "cli.schedules.source.definition": "definição",
    "cli.schedules.source.manual": "manual",
    "cli.schedules.cron": 'Expressão cron de 5 campos, entre aspas. Ex.: "0 6 * * *" (todo dia às 06:00).',
    "cli.schedules.tz": "Fuso IANA (ex.: America/Sao_Paulo) ou 'local' (padrão).",
    "cli.schedules.missed": "Disparos perdidos com o servidor desligado: skip (padrão), run_once ou run_all.",
    "cli.schedules.overlap": "Se o run anterior ainda roda: skip (padrão) ou queue.",
    "cli.schedules.disabled": "Cria o agendamento desabilitado.",
    "cli.schedules.created": "Agendamento {id} criado para {pipeline}: {cron}",
    "cli.schedules.upcoming": "próximos disparos: {fires}",
    "cli.schedules.enabled": "Agendamento {id} habilitado; próximo disparo: {next}",
    "cli.schedules.disabled_done": "Agendamento {id} desabilitado.",
    "cli.delete.yes": "Não pede confirmação.",
    "cli.delete.confirm": (
        "Excluir a pipeline '{name}' do servidor, com versões, agendamentos e runs? "
        "O arquivo .py não é apagado"
    ),
    "cli.delete.aborted": "Nada foi excluído.",
    "cli.delete.done": (
        "Pipeline '{name}' excluída. O arquivo .py continua no lugar; para voltar, registre de novo."
    ),
    "cli.schedules.removed": "Agendamento {id} removido.",
    "cli.secrets.help": "Guarda segredos cifrados para usar nas tarefas com ${secret:NOME}.",
    "cli.secrets.value": (
        "Valor do segredo (evite: fica no histórico do terminal; prefira o pedido interativo)."
    ),
    "cli.secrets.stdin": "Lê o valor da entrada padrão.",
    "cli.secrets.prompt": "Valor de {name}",
    "cli.secrets.empty": "O valor do segredo não pode ser vazio.",
    "cli.secrets.created": "Segredo {name} criado.",
    "cli.secrets.updated": "Segredo {name} atualizado.",
    "cli.secrets.none": "Nenhum segredo. Crie com: pipeorc secrets set NOME",
    "cli.secrets.title": "Segredos (só os nomes)",
    "cli.secrets.removed": "Segredo {name} removido.",
    "cli.alerts.help": "Avisa por e-mail ou webhook quando um run da pipeline falha.",
    "cli.alerts.channel": "Canal: email, webhook ou o canal de um plugin (veja: pipeorc alerts channels).",
    "cli.alerts.target": "E-mail(s) separados por vírgula, URL do webhook ou ${secret:NOME}.",
    "cli.alerts.disabled": "Cria a regra desabilitada.",
    "cli.alerts.empty": (
        "Nenhum alerta em {pipeline}. Crie com: pipeorc alerts add {pipeline} email voce@empresa.com"
    ),
    "cli.alerts.title": "Alertas de {pipeline}",
    "cli.alerts.channels_title": "Canais de alerta",
    "cli.alerts.created": "Alerta {id} criado: {channel} → {target}. Teste com: pipeorc alerts test {id}",
    "cli.alerts.removed": "Alerta {id} removido.",
    "cli.alerts.test_sent": "Teste enviado por {channel} para {target}.",
    "cli.alerts.test_failed": "O teste falhou: {error}",
    "cli.triggers.help": "Dispara a pipeline por webhook ou quando outra pipeline termina.",
    "cli.triggers.webhook": "Cria um webhook de entrada (o token aparece só agora).",
    "cli.triggers.after": "Roda esta pipeline quando a pipeline indicada terminar.",
    "cli.triggers.on": "Com --after: success (padrão, só com sucesso) ou any (qualquer término).",
    "cli.triggers.need_kind": "Informe --webhook ou --after <pipeline>.",
    "cli.triggers.empty": "Nenhum gatilho em {pipeline}.",
    "cli.triggers.title": "Gatilhos de {pipeline}",
    "cli.triggers.created_webhook": (
        "Webhook {id} criado. Guarde a URL agora; o token não será mostrado de novo:\n  {url}\n"
        "Chame com POST (corpo JSON opcional com os parâmetros); não precisa do token da API."
    ),
    "cli.triggers.created_after": "Gatilho {id} criado: {pipeline} roda quando {upstream} terminar ({on}).",
    "cli.triggers.on.success": "com sucesso",
    "cli.triggers.on.any": "com qualquer resultado",
    "cli.triggers.removed": "Gatilho {id} removido.",
    "cli.token.help": "Cria, lista e revoga tokens da API; reset recupera o acesso da CLI.",
    "cli.token.all": "Inclui tokens revogados.",
    "cli.token.created": "Token {id} criado. Guarde o valor agora; ele não será mostrado de novo:\n  {token}",
    "cli.token.title": "Tokens da API",
    "cli.token.current": "em uso",
    "cli.token.revoked": "Token {id} revogado.",
    "cli.token.revoked_current": (
        "Esse era o token em uso por esta CLI. Para recuperar o acesso: pipeorc token reset"
    ),
    "cli.token.reset": "Novo token da CLI gravado em {config}:\n  {token}",
    "cli.register.schedule_on": "  agendamento ativo ({cron}); próximo disparo: {next}",
    "cli.register.schedule_off": (
        "  agendamento ({cron}) desabilitado; habilite com: pipeorc schedules enable <id>"
    ),
}
