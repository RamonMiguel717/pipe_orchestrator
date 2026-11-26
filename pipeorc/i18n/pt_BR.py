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
    # Engine
    "engine.skipped_dependency": "pulada: a dependência '{dep}' terminou em {state}",
    "engine.timeout": "tempo limite de {seconds}s excedido",
    "engine.exit_code": "a tarefa terminou com código de saída {code}",
    "engine.protocol_error": "erro de protocolo do runner (código 2); veja o log",
    "engine.secret_unsupported": (
        "o parâmetro '{param}' referencia ${{secret:{name}}}; segredos chegam na Sprint 2"
    ),
    "engine.param_missing": "o parâmetro '{param}' referencia ${{param:{name}}}, que a pipeline não define",
    "engine.server_restart": "o servidor foi reiniciado enquanto o run estava em execução",
    "engine.outputs_unreadable": "não foi possível ler outputs.json da tarefa a montante '{dep}'",
    # Servidor
    "server.started": "Servidor em http://{host}:{port}  (API: /api/v1, docs: /api/docs)",
    "server.migrations": "Aplicando migrações do banco...",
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
    "cli.err.not_initialized": "Diretório de dados não inicializado em {home}. Rode: pipeorc init",
    "cli.doctor.title": "Diagnóstico",
    "cli.doctor.server_up": "Servidor respondendo em {url} (versão {version})",
    "cli.doctor.server_down": "Servidor não está respondendo em {url}",
    "cli.doctor.token_ok": "Token da API presente no config.toml",
    "cli.doctor.token_missing": "Token da API ausente; rode: pipeorc init",
    "cli.ui.opening": "Abrindo a interface em {url}",
    "cli.server.already": "O servidor já está respondendo em {url}",
    "cli.server.starting": "Iniciando o servidor em {url} (Ctrl+C para parar)",
    "cli.server.started_detached": "Servidor iniciado em segundo plano em {url} (PID {pid})",
    "cli.server.stopped": "Servidor parado.",
    "cli.server.no_pid": "Nenhum servidor em segundo plano registrado (sem arquivo de PID).",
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
}
