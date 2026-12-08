"""CLI `pipeorc` — comandos do ADR-0011 (Sprint 0). Textos em pt-BR via catálogo."""

from __future__ import annotations

import errno
import json
import os
import sys
import threading
import webbrowser
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

import pipeorc
from pipeorc.config import Settings, load_settings
from pipeorc.i18n import t
from pipeorc.sdk.client import ApiClient, ApiClientError, ServerUnavailable

app = typer.Typer(
    name="pipeorc",
    help=t("cli.help"),
    no_args_is_help=True,
    add_completion=False,
    rich_markup_mode="rich",
)
server_app = typer.Typer(help=t("cli.server.help"), no_args_is_help=True)
ir_app = typer.Typer(help=t("cli.ir.help"), no_args_is_help=True)
runs_app = typer.Typer(help=t("cli.runs.help"), invoke_without_command=True)
schedules_app = typer.Typer(help=t("cli.schedules.help"), no_args_is_help=True)
secrets_app = typer.Typer(help=t("cli.secrets.help"), no_args_is_help=True)
token_app = typer.Typer(help=t("cli.token.help"), no_args_is_help=True)
alerts_app = typer.Typer(help=t("cli.alerts.help"), no_args_is_help=True)
triggers_app = typer.Typer(help=t("cli.triggers.help"), no_args_is_help=True)
app.add_typer(server_app, name="server")
app.add_typer(alerts_app, name="alerts")
app.add_typer(triggers_app, name="triggers")
app.add_typer(ir_app, name="ir")
app.add_typer(runs_app, name="runs")
app.add_typer(schedules_app, name="schedules")
app.add_typer(secrets_app, name="secrets")
app.add_typer(token_app, name="token")

console = Console()
err_console = Console(stderr=True)

EXIT_OK, EXIT_FAIL, EXIT_USAGE, EXIT_NO_SERVER = 0, 1, 2, 3
TERMINAL_RUN = {"SUCCESS", "FAILED", "CANCELLED"}
STATE_STYLE = {
    "SUCCESS": "green",
    "FAILED": "red",
    "SKIPPED": "yellow",
    "CANCELLED": "magenta",
    "RUNNING": "cyan",
    "QUEUED": "blue",
    "RETRY_WAIT": "yellow",
    "PENDING": "white",
}

HomeOpt = Annotated[Path | None, typer.Option("--home", help=t("cli.opt.home"), envvar="PIPEORC_HOME")]
JsonOpt = Annotated[bool, typer.Option("--json", help=t("cli.opt.json"))]
ServerOpt = Annotated[str | None, typer.Option("--server", help=t("cli.opt.server"))]
TokenOpt = Annotated[str | None, typer.Option("--token", help=t("cli.opt.token"), envvar="PIPEORC_TOKEN")]


# ---------------------------------------------------------------------------- utilidades
def _settings(home: Path | None) -> Settings:
    return load_settings(home)


def _live_log_line(payload: dict[str, Any]) -> str:
    """Linha de log que chega ao vivo, na mesma forma do log.txt: hora no começo."""
    line = str(payload.get("line", ""))
    return f"{payload['ts']} {line}" if payload.get("ts") else line


def _client(home: Path | None, server: str | None, token: str | None) -> ApiClient:
    s = _settings(home)
    return ApiClient(server or s.base_url, token or s.token)


def _fail(message: str, code: int = EXIT_FAIL) -> None:
    err_console.print(f"[red]{message}[/red]")
    raise typer.Exit(code)


def _handle(exc: Exception) -> None:
    if isinstance(exc, ServerUnavailable):
        _fail(t("cli.err.no_server"), EXIT_NO_SERVER)
    if isinstance(exc, ApiClientError):
        if exc.status == 401:  # a mensagem da API fala de cabeçalho HTTP; quem usa a CLI precisa do comando
            _fail(t("cli.err.unauthorized"), EXIT_FAIL)
        lines = [f"{exc.message} (código {exc.code})"]
        for d in exc.details:
            lines.append(f"  - {d.get('field', '')}: {d.get('message', '')}")
        _fail("\n".join(lines), EXIT_FAIL)
    raise exc


def _style(state: str) -> str:
    return f"[{STATE_STYLE.get(state, 'white')}]{state}[/]"


def _local(value: str | None) -> str:
    """Horário da API (ISO em UTC) no fuso desta máquina, com o deslocamento: 07/12/2026 15:04:05 (-03:00)."""
    if not value:
        return "-"
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return value
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    local = dt.astimezone()
    offset = local.strftime("%z")
    return f"{local:%d/%m/%Y %H:%M:%S} ({offset[:3]}:{offset[3:]})"


def _print_json(data: Any) -> None:
    console.print_json(json.dumps(data, ensure_ascii=False, default=str))


def _version_callback(value: bool) -> None:
    if value:
        console.print(f"pipeorc {pipeorc.__version__}")
        raise typer.Exit()


def _tolerant_streams() -> None:
    """Saída redirecionada no Windows usa a codificação do console (cp1252), que não tem símbolos como "✔":
    em vez de derrubar o comando no meio (um registro ficava pela metade), o símbolo sai como "?"."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None and (getattr(stream, "encoding", None) or "").lower() not in (
            "utf-8",
            "utf8",
        ):
            reconfigure(errors="replace")


@app.callback()
def _root(
    version: Annotated[
        bool, typer.Option("--version", callback=_version_callback, is_eager=True, help=t("cli.opt.version"))
    ] = False,
) -> None:
    """pipeorc"""
    _tolerant_streams()


# ---------------------------------------------------------------------------- init / doctor / ui
@app.command()
def init(home: HomeOpt = None) -> None:
    """Cria o diretório de dados, o config.toml com o token e o banco."""
    from pipeorc.cli import local_ops

    res = local_ops.do_init(home)
    s = res.settings
    if res.created:
        console.print(t("init.created", home=s.home))
        console.print(t("init.token", config=s.config_path, token=res.token))
    else:
        console.print(t("init.exists", home=s.home))
    if res.sync_warning:
        console.print(f"[yellow]{t('init.sync_warning', home=s.home)}[/yellow]")


def _project_dirs(s: Settings) -> list[Path]:
    """Pastas das pipelines registradas, pela API; sem token ou com erro, nenhuma (o diagnóstico segue)."""
    try:
        with ApiClient(s.base_url, s.token) as api:
            return [Path(p["source_path"]).parent for p in api.list_pipelines() if p.get("source_path")]
    except (ApiClientError, ServerUnavailable, OSError):
        return []


@app.command()
def doctor(
    home: HomeOpt = None,
    as_json: JsonOpt = False,
    clean: Annotated[bool, typer.Option("--clean", help=t("cli.doctor.clean"))] = False,
    yes: Annotated[bool, typer.Option("--yes", "-y", help=t("cli.doctor.yes"))] = False,
) -> None:
    """Diagnostica Python, diretório de dados, porta, Docker, contêineres esquecidos e o servidor."""
    from pipeorc.cli import local_ops
    from pipeorc.doctor import docker_ready, orphan_containers, remove_containers, report_rows, run_checks

    s = _settings(home)
    alive = local_ops.server_alive(s)
    checks = run_checks(s.home, s.host, s.port, _project_dirs(s) if alive else [])
    with_docker = docker_ready(checks)
    orphans = orphan_containers(s.home, bool(alive)) if with_docker else []
    if clean and orphans:
        if not yes and not as_json and not typer.confirm(t("docker.orphans_confirm", count=len(orphans))):
            raise typer.Exit(EXIT_FAIL)
        removed = remove_containers([c.id for c in orphans])
        if not as_json:
            console.print(t("docker.orphans_removed", count=removed))
        orphans = orphan_containers(s.home, bool(alive))
    rows = report_rows(
        checks,
        base_url=s.base_url,
        server_version=alive["version"] if alive else None,
        has_token=bool(s.token),
        orphans=orphans if with_docker else None,
    )
    if as_json:
        _print_json(rows)
        return
    table = Table(title=t("cli.doctor.title"))
    table.add_column("verificação")
    table.add_column("status")
    table.add_column("detalhe")
    for row in rows:
        color = {"ok": "green", "warn": "yellow", "error": "red"}[row["status"]]
        table.add_row(row["name"], f"[{color}]{row['status']}[/{color}]", row["message"])
    console.print(table)


@app.command()
def ui(home: HomeOpt = None, no_browser: Annotated[bool, typer.Option("--no-browser")] = False) -> None:
    """Abre a interface web no navegador, já autenticada."""
    s = _settings(home)
    url = f"{s.base_url}/#token={s.token or ''}"
    console.print(t("cli.ui.opening", url=s.base_url))
    if not no_browser:
        webbrowser.open(url)


# ---------------------------------------------------------------------------- server
@server_app.command("start")
def server_start(
    home: HomeOpt = None,
    host: Annotated[str | None, typer.Option("--host")] = None,
    port: Annotated[int | None, typer.Option("--port")] = None,
    detach: Annotated[bool, typer.Option("--detach", "-d", help=t("cli.server.detach"))] = False,
) -> None:
    """Inicia o servidor local (primeiro plano, ou em segundo plano com --detach)."""
    from pipeorc.cli import local_ops

    s = load_settings(home, host=host, port=port)
    if not s.config_path.exists():
        _fail(t("cli.err.not_initialized", home=s.home), EXIT_USAGE)
    if local_ops.server_alive(s):
        console.print(t("cli.server.already", url=s.base_url))
        return
    if detach:
        try:
            pid = local_ops.start_detached(s)
        except (RuntimeError, TimeoutError) as e:
            _fail(str(e))
        console.print(t("cli.server.started_detached", url=s.base_url, pid=pid))
        return
    console.print(t("cli.server.starting", url=s.base_url))
    local_ops.start_foreground(s)


@server_app.command("stop")
def server_stop(home: HomeOpt = None) -> None:
    """Para o servidor iniciado com --detach."""
    from pipeorc.cli import local_ops

    s = _settings(home)
    result = local_ops.stop_detached(s)
    if result == "stopped":
        console.print(t("cli.server.stopped"))
        return
    console.print(t("cli.server.stale_pid") if result == "stale" else t("cli.server.no_pid"))
    if local_ops.server_alive(s):
        console.print(t("cli.server.still_running", url=s.base_url))


@server_app.command("status")
def server_status(home: HomeOpt = None, as_json: JsonOpt = False) -> None:
    """Mostra se o servidor está respondendo."""
    from pipeorc.cli import local_ops

    s = _settings(home)
    alive = local_ops.server_alive(s)
    data = {
        "url": s.base_url,
        "alive": bool(alive),
        "version": alive["version"] if alive else None,
        "pid": local_ops.read_pid(s),
    }
    if as_json:
        _print_json(data)
        return
    if alive:
        console.print(t("cli.doctor.server_up", url=s.base_url, version=alive["version"]))
    else:
        console.print(t("cli.doctor.server_down", url=s.base_url))
        raise typer.Exit(EXIT_NO_SERVER)


# ---------------------------------------------------------------------------- register / pipelines / show
def _discover(path: Path, python: str) -> dict[str, Any]:
    from pipeorc.sdk.discovery import DiscoveryError, discover_in_subprocess

    try:
        return discover_in_subprocess(path, python)
    except DiscoveryError as e:
        key = "cli.register.tag_error" if e.kind == "tags" else "cli.register.import_error"
        _fail(t(key, path=path, detail=e.detail))
        raise  # _fail sempre sai; a linha existe para o verificador de tipos


def _python_files(path: Path) -> list[Path]:
    from pipeorc.sdk.discovery import python_files

    return python_files(path)


@app.command()
def register(
    paths: Annotated[list[Path], typer.Argument(help=t("cli.register.paths"))],
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
    as_json: JsonOpt = False,
) -> None:
    """Descobre as pipelines com tags nos arquivos e as registra no servidor."""
    s = _settings(home)
    results = []
    try:
        with _client(home, server, token) as api:
            for path in paths:
                for file in _python_files(path.resolve()):
                    if not file.exists():
                        _fail(t("cli.register.missing", path=file), EXIT_USAGE)
                    found = _discover(file, s.local_python)
                    for warning in found["warnings"]:
                        err_console.print(f"[yellow]{t('cli.register.warning', text=warning)}[/yellow]")
                    for ir in found["pipelines"]:
                        res = api.register(ir)
                        results.append(res)
                        if not as_json:
                            name = res["pipeline"]["name"]
                            key = "cli.register.created" if res["created"] else "cli.register.unchanged"
                            console.print(t(key, name=name, version=res["version"]["number"], file=file.name))
                            sch = res.get("schedule")
                            if sch and sch.get("enabled") and sch.get("next_fire_at"):
                                console.print(
                                    t(
                                        "cli.register.schedule_on",
                                        cron=sch["cron"],
                                        next=_local(sch["next_fire_at"]),
                                    )
                                )
                            elif sch and not sch.get("enabled"):
                                console.print(t("cli.register.schedule_off", cron=sch["cron"]))
                            if res.get("diff"):
                                d = res["diff"]
                                console.print(
                                    t(
                                        "cli.register.diff",
                                        added=d["added"],
                                        removed=d["removed"],
                                        changed=d["changed"],
                                    )
                                )
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json(results)
    elif not results:
        _fail(t("cli.register.none"), EXIT_USAGE)


@app.command()
def pipelines(
    home: HomeOpt = None, server: ServerOpt = None, token: TokenOpt = None, as_json: JsonOpt = False
) -> None:
    """Lista as pipelines registradas."""
    try:
        with _client(home, server, token) as api:
            items = api.list_pipelines()
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json(items)
        return
    if not items:
        console.print(t("cli.pipelines.empty"))
        return
    table = Table(title=t("cli.pipelines.title"))
    for col in (
        "nome",
        "versão",
        "origem",
        "agendamento",
        "próximo disparo",
        "runs simultâneos",
        "descrição",
    ):
        table.add_column(col)
    for p in items:
        table.add_row(
            p["name"],
            str(p["latest_version"]),
            p["source_kind"],
            p.get("schedule") or "-",
            _local(p.get("next_fire_at")),
            str(p.get("max_parallel_runs", 1)),
            p["description"],
        )
    console.print(table)


@app.command()
def show(
    name: str,
    version: Annotated[int | None, typer.Option("--version", "-v")] = None,
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
    as_json: JsonOpt = False,
) -> None:
    """Detalha uma pipeline: tarefas, tipos, dependências inferidas, executores e parâmetros."""
    try:
        with _client(home, server, token) as api:
            pipe = api.get_pipeline(name)
            number = version or pipe["latest_version"]
            ir = api.version_ir(name, number)
            versions = api.versions(name)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json({"pipeline": pipe, "version": number, "ir": ir, "versions": versions})
        return
    console.print(f"[bold]{pipe['name']}[/bold] v{number}  ({pipe['source_kind']})  {pipe['description']}")
    if ir["pipeline"].get("schedule"):
        console.print(t("cli.show.schedule", cron=ir["pipeline"]["schedule"]["cron"]))
    if ir["pipeline"].get("params"):
        console.print(t("cli.show.params", params=json.dumps(ir["pipeline"]["params"], ensure_ascii=False)))
    table = Table(title=t("cli.show.tasks"))
    for col in ("tarefa", "tipo", "dados ←", "ordem ←", "executor", "parâmetros"):
        table.add_column(col)
    for tk in ir["tasks"]:
        data = ", ".join(f"{k}←{v}" for k, v in tk["inputs"].items()) or "-"
        order = ", ".join(tk["after"]) or "-"
        ex = tk["executor"]["kind"] + (f" ({tk['executor']['image']})" if tk["executor"].get("image") else "")
        table.add_row(
            tk["id"],
            tk["type"],
            data,
            order,
            ex,
            json.dumps(tk["params"], ensure_ascii=False) if tk["params"] else "-",
        )
    console.print(table)
    console.print(t("cli.show.versions", numbers=", ".join(str(v["number"]) for v in versions)))


# ---------------------------------------------------------------------------- run / runs / logs
def _parse_params(items: list[str]) -> dict[str, Any]:
    params: dict[str, Any] = {}
    for item in items:
        if "=" not in item:
            _fail(t("cli.run.bad_param", item=item), EXIT_USAGE)
        k, _, v = item.partition("=")
        try:
            params[k] = json.loads(v)
        except json.JSONDecodeError:
            params[k] = v
    return params


def _pull_line(p: dict[str, Any], seen: dict[str, int]) -> str | None:
    """Progresso do download da imagem (S1-04): uma linha a cada 10% para não inundar o terminal.

    Início e fim já aparecem no log do passo ("Baixando a imagem…", "Imagem … baixada em N s").
    """
    key = f"{p.get('task_id')}:{p.get('image')}"
    status = p.get("status")
    if status == "started":
        seen[key] = 0
        return None
    if status == "done":
        return None
    if status == "failed":
        return t("cli.watch.pull_failed", image=p.get("image"), error=p.get("error") or "")
    percent = p.get("percent")
    if isinstance(percent, int) and percent >= seen.get(key, 0) + 10:
        seen[key] = percent - percent % 10
        return t("cli.watch.pull_progress", image=p.get("image"), percent=percent)
    return None


def _watch(api: ApiClient, run_id: str) -> str:
    """Acompanha um run por SSE e devolve o estado final."""
    final = None
    pulls: dict[str, int] = {}
    try:
        for ev in api.run_events(run_id, include_logs=True):
            if ev.event == "log":
                p = ev.json()
                console.print(f"  [dim]{escape(p['task_id'])}[/dim] │ {escape(p['line'])}", highlight=False)
            elif ev.event == "pull.progress":
                p = ev.json()
                line = _pull_line(p, pulls)
                if line:
                    console.print(f"  [dim]{escape(p['task_id'])}[/dim] │ [cyan]{escape(line)}[/cyan]")
            elif ev.event == "task.state":
                p = ev.json()
                err = p.get("error")
                suffix = f"  [red]{escape(err)}[/red]" if err and p["state"] != "RUNNING" else ""
                console.print(f"{escape('[' + p['task_id'] + ']')} {_style(p['state'])}{suffix}")
            elif ev.event == "run.state":
                p = ev.json()
                if p["state"] in TERMINAL_RUN:
                    final = p["state"]
                    break
    except KeyboardInterrupt:
        console.print(t("cli.run.detached", run_id=run_id))
        raise typer.Exit(EXIT_FAIL) from None
    if final is None:
        final = api.get_run(run_id)["state"]
    return final


@app.command()
def run(
    name: str,
    param: Annotated[list[str] | None, typer.Option("--param", "-p", help=t("cli.run.param"))] = None,
    version: Annotated[int | None, typer.Option("--version", "-v")] = None,
    watch: Annotated[bool, typer.Option("--watch", "-w", help=t("cli.run.watch"))] = False,
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
    as_json: JsonOpt = False,
) -> None:
    """Dispara um run. Com --watch acompanha estados e logs e sai com 0 (sucesso) ou 1 (falha)."""
    params = _parse_params(param or [])
    try:
        with _client(home, server, token) as api:
            created = api.create_run(name, params, version, trigger="manual")
            run_id = created["id"]
            if not watch:
                if as_json:
                    _print_json(created)
                else:
                    console.print(t("cli.run.created", run_id=run_id, name=name))
                return
            console.print(t("cli.run.watching", run_id=run_id, name=name))
            final = _watch(api, run_id)
            data = api.get_run(run_id)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json(data)
    else:
        console.print(t("cli.run.finished", state=_style(final), run_id=run_id))
        if data.get("error"):
            console.print(f"[red]{data['error']}[/red]")
    raise typer.Exit(EXIT_OK if final == "SUCCESS" else EXIT_FAIL)


@runs_app.callback(invoke_without_command=True)
def runs(
    ctx: typer.Context,
    pipeline: Annotated[str | None, typer.Option("--pipeline")] = None,
    state: Annotated[str | None, typer.Option("--state")] = None,
    since: Annotated[str | None, typer.Option("--since", help=t("cli.runs.since"))] = None,
    until: Annotated[str | None, typer.Option("--until", help=t("cli.runs.until"))] = None,
    limit: Annotated[int, typer.Option("--limit")] = 20,
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
    as_json: JsonOpt = False,
) -> None:
    """Lista os runs mais recentes (filtros por pipeline, estado e período). Subcomandos: cancel, prune."""
    if ctx.invoked_subcommand is not None:
        return
    try:
        with _client(home, server, token) as api:
            page = api.list_runs(pipeline=pipeline, state=state, since=since, until=until, limit=limit)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json(page)
        return
    table = Table(title=t("cli.runs.title"))
    for col in ("run", "pipeline", "estado", "gatilho", "criado em", "terminado em"):
        table.add_column(col)
    for r in page["items"]:
        table.add_row(
            r["id"],
            r["pipeline_name"],
            _style(r["state"]),
            r["trigger"],
            _local(r["created_at"]),
            _local(r["finished_at"]),
        )
    console.print(table)
    if page.get("next_cursor"):
        console.print(t("cli.runs.more", cursor=page["next_cursor"]))


@runs_app.command("cancel")
def runs_cancel(
    run_id: str,
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
    as_json: JsonOpt = False,
) -> None:
    """Cancela um run na fila ou em execução."""
    try:
        with _client(home, server, token) as api:
            res = api.cancel_run(run_id)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json(res)
        return
    key = "cli.runs.cancelled" if res["result"] == "cancelled" else "cli.runs.cancel_requested"
    console.print(t(key, run_id=run_id))


@runs_app.command("prune")
def runs_prune(
    days: Annotated[int | None, typer.Option("--days", help=t("cli.prune.days"))] = None,
    keep: Annotated[int | None, typer.Option("--keep", help=t("cli.prune.keep"))] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run", help=t("cli.prune.dry_run"))] = False,
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
    as_json: JsonOpt = False,
) -> None:
    """Remove runs terminados fora da retenção (linhas e diretórios das tentativas)."""
    try:
        with _client(home, server, token) as api:
            res = api.prune_runs(days=days, keep=keep, dry_run=dry_run)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json(res)
        return
    size = f"{res['freed_bytes'] / 1024:.1f} KB"
    key = "cli.prune.would" if res["dry_run"] else "cli.prune.done"
    console.print(t(key, count=res["count"], size=size))


# ---------------------------------------------------------------------------- configure
@app.command()
def configure(
    name: str,
    max_parallel_runs: Annotated[
        int | None, typer.Option("--max-parallel-runs", min=1, max=100, help=t("cli.configure.max_parallel"))
    ] = None,
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
    as_json: JsonOpt = False,
) -> None:
    """Ajusta configurações de uma pipeline no servidor (ex.: quantos runs dela podem rodar juntos)."""
    if max_parallel_runs is None:
        _fail(t("cli.configure.nothing"), EXIT_USAGE)
    try:
        with _client(home, server, token) as api:
            pipe = api.patch_pipeline(name, max_parallel_runs=max_parallel_runs)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json(pipe)
        return
    console.print(t("cli.configure.done", name=pipe["name"], max_parallel_runs=pipe["max_parallel_runs"]))


@app.command()
def delete(
    name: str,
    yes: Annotated[bool, typer.Option("--yes", "-y", help=t("cli.delete.yes"))] = False,
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
) -> None:
    """Exclui uma pipeline do servidor, com versões, agendamentos e runs. O arquivo .py não é tocado."""
    if not yes and not typer.confirm(t("cli.delete.confirm", name=name)):
        console.print(t("cli.delete.aborted"))
        raise typer.Exit(EXIT_FAIL)
    try:
        with _client(home, server, token) as api:
            api.delete_pipeline(name)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    console.print(t("cli.delete.done", name=name))


# ---------------------------------------------------------------------------- schedules
@schedules_app.command("list")
def schedules_list(
    pipeline: Annotated[str | None, typer.Option("--pipeline")] = None,
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
    as_json: JsonOpt = False,
) -> None:
    """Lista os agendamentos."""
    try:
        with _client(home, server, token) as api:
            items = api.list_schedules(pipeline)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json(items)
        return
    if not items:
        console.print(t("cli.schedules.empty"))
        return
    table = Table(title=t("cli.schedules.title"))
    for col in (
        "id",
        "pipeline",
        "cron",
        "fuso",
        "ativo",
        "origem",
        "perdidos",
        "sobreposição",
        "próximo disparo",
    ):
        table.add_column(col)
    for s in items:
        table.add_row(
            s["id"],
            s["pipeline_name"],
            s["cron"],
            s["timezone"],
            "sim" if s["enabled"] else "não",
            t(f"cli.schedules.source.{s['source']}"),
            s["missed_policy"],
            s["overlap_policy"],
            _local(s["next_fire_at"]),
        )
    console.print(table)


@schedules_app.command("add")
def schedules_add(
    pipeline: str,
    cron_expr: Annotated[str, typer.Argument(metavar="CRON", help=t("cli.schedules.cron"))],
    timezone: Annotated[str, typer.Option("--tz", help=t("cli.schedules.tz"))] = "local",
    missed: Annotated[str, typer.Option("--missed", help=t("cli.schedules.missed"))] = "skip",
    overlap: Annotated[str, typer.Option("--overlap", help=t("cli.schedules.overlap"))] = "skip",
    max_catchup: Annotated[int, typer.Option("--max-catchup", min=1)] = 10,
    disabled: Annotated[bool, typer.Option("--disabled", help=t("cli.schedules.disabled"))] = False,
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
    as_json: JsonOpt = False,
) -> None:
    """Cria um agendamento cron para uma pipeline."""
    body = {
        "pipeline": pipeline,
        "cron": cron_expr,
        "timezone": timezone,
        "enabled": not disabled,
        "missed_policy": missed,
        "overlap_policy": overlap,
        "max_catchup": max_catchup,
    }
    try:
        with _client(home, server, token) as api:
            sch = api.create_schedule(body)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json(sch)
        return
    console.print(t("cli.schedules.created", id=sch["id"], pipeline=sch["pipeline_name"], cron=sch["cron"]))
    if sch["upcoming"]:
        console.print(t("cli.schedules.upcoming", fires=", ".join(_local(f) for f in sch["upcoming"])))


def _set_enabled(
    schedule_id: str, enabled: bool, home: Path | None, server: str | None, token: str | None
) -> None:
    try:
        with _client(home, server, token) as api:
            sch = api.update_schedule(schedule_id, {"enabled": enabled})
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    key = "cli.schedules.enabled" if enabled else "cli.schedules.disabled_done"
    console.print(t(key, id=sch["id"], next=_local(sch["next_fire_at"])))


@schedules_app.command("enable")
def schedules_enable(
    schedule_id: str, home: HomeOpt = None, server: ServerOpt = None, token: TokenOpt = None
) -> None:
    """Habilita um agendamento (conta a partir de agora; não recupera o período desabilitado)."""
    _set_enabled(schedule_id, True, home, server, token)


@schedules_app.command("disable")
def schedules_disable(
    schedule_id: str, home: HomeOpt = None, server: ServerOpt = None, token: TokenOpt = None
) -> None:
    """Desabilita um agendamento."""
    _set_enabled(schedule_id, False, home, server, token)


@schedules_app.command("rm")
def schedules_rm(
    schedule_id: str, home: HomeOpt = None, server: ServerOpt = None, token: TokenOpt = None
) -> None:
    """Remove um agendamento."""
    try:
        with _client(home, server, token) as api:
            api.delete_schedule(schedule_id)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    console.print(t("cli.schedules.removed", id=schedule_id))


# ---------------------------------------------------------------------------- secrets
@secrets_app.command("set")
def secrets_set(
    name: str,
    value: Annotated[str | None, typer.Option("--value", help=t("cli.secrets.value"))] = None,
    stdin: Annotated[bool, typer.Option("--stdin", help=t("cli.secrets.stdin"))] = False,
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
) -> None:
    """Cria ou atualiza um segredo. Sem --value nem --stdin, pede o valor sem mostrá-lo."""
    if stdin:
        value = sys.stdin.read().rstrip("\r\n")
    elif value is None:
        value = typer.prompt(t("cli.secrets.prompt", name=name), hide_input=True)
    if not value:
        _fail(t("cli.secrets.empty"), EXIT_USAGE)
    try:
        with _client(home, server, token) as api:
            created = api.set_secret(name, value)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    console.print(t("cli.secrets.created" if created else "cli.secrets.updated", name=name))


@secrets_app.command("list")
def secrets_list(
    home: HomeOpt = None, server: ServerOpt = None, token: TokenOpt = None, as_json: JsonOpt = False
) -> None:
    """Lista os nomes dos segredos (os valores nunca são mostrados)."""
    try:
        with _client(home, server, token) as api:
            items = api.list_secrets()
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json(items)
        return
    if not items:
        console.print(t("cli.secrets.none"))
        return
    table = Table(title=t("cli.secrets.title"))
    for col in ("nome", "criado em", "atualizado em"):
        table.add_column(col)
    for s in items:
        table.add_row(s["name"], _local(s["created_at"]), _local(s["updated_at"]))
    console.print(table)


@secrets_app.command("rm")
def secrets_rm(name: str, home: HomeOpt = None, server: ServerOpt = None, token: TokenOpt = None) -> None:
    """Remove um segredo."""
    try:
        with _client(home, server, token) as api:
            api.delete_secret(name)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    console.print(t("cli.secrets.removed", name=name))


# ---------------------------------------------------------------------------- alerts
@alerts_app.command("list")
def alerts_list(
    pipeline: str,
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
    as_json: JsonOpt = False,
) -> None:
    """Lista as regras de alerta de uma pipeline."""
    try:
        with _client(home, server, token) as api:
            items = api.list_alerts(pipeline)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json(items)
        return
    if not items:
        console.print(t("cli.alerts.empty", pipeline=pipeline), markup=False)
        return
    table = Table(title=t("cli.alerts.title", pipeline=pipeline))
    for col in ("id", "canal", "destino", "ativo", "criado em"):
        table.add_column(col)
    for a in items:
        table.add_row(
            a["id"],
            a["channel"],
            escape(a["target"]),
            "sim" if a["enabled"] else "não",
            _local(a["created_at"]),
        )
    console.print(table)


@alerts_app.command("channels")
def alerts_channels(
    home: HomeOpt = None, server: ServerOpt = None, token: TokenOpt = None, as_json: JsonOpt = False
) -> None:
    """Lista os canais de alerta disponíveis (núcleo e plugins)."""
    try:
        with _client(home, server, token) as api:
            items = api.alert_channels()
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json(items)
        return
    table = Table(title=t("cli.alerts.channels_title"))
    for col in ("canal", "plugin"):
        table.add_column(col)
    for c in items:
        table.add_row(c["name"], c["plugin"] or "-")
    console.print(table)


@alerts_app.command("add")
def alerts_add(
    pipeline: str,
    channel: Annotated[str, typer.Argument(help=t("cli.alerts.channel"))],
    target: Annotated[str, typer.Argument(help=t("cli.alerts.target"))],
    disabled: Annotated[bool, typer.Option("--disabled", help=t("cli.alerts.disabled"))] = False,
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
    as_json: JsonOpt = False,
) -> None:
    """Cria uma regra de alerta: avisa quando um run da pipeline falhar."""
    try:
        with _client(home, server, token) as api:
            rule = api.create_alert(pipeline, channel, target, enabled=not disabled)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json(rule)
        return
    console.print(
        t("cli.alerts.created", id=rule["id"], channel=rule["channel"], target=rule["target"]), markup=False
    )


@alerts_app.command("rm")
def alerts_rm(
    pipeline: str, rule_id: str, home: HomeOpt = None, server: ServerOpt = None, token: TokenOpt = None
) -> None:
    """Remove uma regra de alerta."""
    try:
        with _client(home, server, token) as api:
            api.delete_alert(pipeline, rule_id)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    console.print(t("cli.alerts.removed", id=rule_id))


@alerts_app.command("test")
def alerts_test(
    rule_id: str,
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
    as_json: JsonOpt = False,
) -> None:
    """Envia um alerta de teste pela regra, sem precisar de um run com falha."""
    try:
        with _client(home, server, token) as api:
            res = api.test_alert(rule_id)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json(res)
        return
    if res["status"] != "sent":
        _fail(escape(t("cli.alerts.test_failed", error=res["error"] or "-")))
    console.print(t("cli.alerts.test_sent", channel=res["channel"], target=res["target"]), markup=False)


# ---------------------------------------------------------------------------- triggers
@triggers_app.command("list")
def triggers_list(
    pipeline: str,
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
    as_json: JsonOpt = False,
) -> None:
    """Lista os gatilhos de uma pipeline (webhooks aparecem sem o token)."""
    try:
        with _client(home, server, token) as api:
            items = api.list_triggers(pipeline)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json(items)
        return
    if not items:
        console.print(t("cli.triggers.empty", pipeline=pipeline))
        return
    table = Table(title=t("cli.triggers.title", pipeline=pipeline))
    for col in ("id", "tipo", "detalhe", "ativo", "criado em"):
        table.add_column(col)
    for tr in items:
        if tr["kind"] == "webhook":
            kind, detail = "webhook", tr["path"] or "-"
        else:
            kind = "ao concluir"
            detail = f"{tr['upstream']} ({t('cli.triggers.on.' + tr['on'])})"
        table.add_row(tr["id"], kind, detail, "sim" if tr["enabled"] else "não", _local(tr["created_at"]))
    console.print(table)


@triggers_app.command("add")
def triggers_add(
    pipeline: str,
    webhook: Annotated[bool, typer.Option("--webhook", help=t("cli.triggers.webhook"))] = False,
    after: Annotated[str | None, typer.Option("--after", help=t("cli.triggers.after"))] = None,
    on: Annotated[str, typer.Option("--on", help=t("cli.triggers.on"))] = "success",
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
    as_json: JsonOpt = False,
) -> None:
    """Cria um gatilho: --webhook (URL para outro sistema chamar) ou --after <pipeline>."""
    if webhook == (after is not None):
        _fail(t("cli.triggers.need_kind"), EXIT_USAGE)
    body: dict[str, Any] = (
        {"kind": "webhook"} if webhook else {"kind": "after_pipeline", "upstream": after, "on": on}
    )
    try:
        with _client(home, server, token) as api:
            tr = api.create_trigger(pipeline, body)
            base = api.base_url
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json(tr)
        return
    if tr["kind"] == "webhook":
        url = f"{base.rstrip('/')}/api/v1/hooks/{pipeline}/{tr['token']}"
        console.print(t("cli.triggers.created_webhook", id=tr["id"], url=url), markup=False)
    else:
        on_text = t("cli.triggers.on." + tr["on"])
        console.print(
            t(
                "cli.triggers.created_after",
                id=tr["id"],
                pipeline=pipeline,
                upstream=tr["upstream"],
                on=on_text,
            )
        )


@triggers_app.command("rm")
def triggers_rm(
    pipeline: str, trigger_id: str, home: HomeOpt = None, server: ServerOpt = None, token: TokenOpt = None
) -> None:
    """Remove um gatilho (um webhook removido passa a responder 404)."""
    try:
        with _client(home, server, token) as api:
            api.delete_trigger(pipeline, trigger_id)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    console.print(t("cli.triggers.removed", id=trigger_id))


# ---------------------------------------------------------------------------- token
@token_app.command("create")
def token_create(
    label: Annotated[str, typer.Option("--label")] = "",
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
    as_json: JsonOpt = False,
) -> None:
    """Cria um token da API para integrações. O valor aparece só agora."""
    try:
        with _client(home, server, token) as api:
            created = api.create_token(label)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json(created)
        return
    console.print(t("cli.token.created", id=created["id"], token=created["token"]))


@token_app.command("list")
def token_list(
    include_revoked: Annotated[bool, typer.Option("--all", help=t("cli.token.all"))] = False,
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
    as_json: JsonOpt = False,
) -> None:
    """Lista os tokens (sem os valores)."""
    try:
        with _client(home, server, token) as api:
            items = api.list_tokens(include_revoked)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if as_json:
        _print_json(items)
        return
    table = Table(title=t("cli.token.title"))
    for col in ("id", "rótulo", "criado em", "último uso", "revogado em", ""):
        table.add_column(col)
    for tok in items:
        table.add_row(
            tok["id"],
            tok["label"] or "-",
            _local(tok["created_at"]),
            _local(tok["last_used_at"]),
            _local(tok["revoked_at"]),
            t("cli.token.current") if tok["current"] else "",
        )
    console.print(table)


@token_app.command("revoke")
def token_revoke(
    token_id: str, home: HomeOpt = None, server: ServerOpt = None, token: TokenOpt = None
) -> None:
    """Revoga um token. Se for o token em uso pela CLI, recupere o acesso com: pipeorc token reset"""
    try:
        with _client(home, server, token) as api:
            res = api.revoke_token(token_id)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    console.print(t("cli.token.revoked", id=token_id))
    if res.get("current"):
        console.print(f"[yellow]{t('cli.token.revoked_current')}[/yellow]")


@token_app.command("reset")
def token_reset(home: HomeOpt = None) -> None:
    """Gera um novo token para a CLI direto no diretório de dados (acesso local; não usa a API)."""
    from pipeorc.cli import local_ops

    s = _settings(home)
    if not s.config_path.exists():
        _fail(t("cli.err.not_initialized", home=s.home), EXIT_USAGE)
    new_token = local_ops.reset_cli_token(s)
    console.print(t("cli.token.reset", config=s.config_path, token=new_token))


TERMINAL_TASK = {"SUCCESS", "FAILED", "SKIPPED", "CANCELLED"}


def _follow_all(api: ApiClient, run_id: str, tasks: list[dict[str, Any]]) -> None:
    """D-2: segue os logs de todos os passos do run ao mesmo tempo, com o nome do passo no início da
    linha. Cada tentativa é lida pelo fluxo próprio dela (o servidor manda o que já existe e depois o
    que chega, sem buraco entre os dois); passos que começam depois são descobertos pelos eventos do run."""
    followed: set[tuple[str, int]] = set()
    lock = threading.Lock()
    workers: list[threading.Thread] = []
    width = max((len(tk["task_id"]) for tk in tasks), default=0)

    def emit(task_id: str, line: str) -> None:
        console.print(f"[dim]{escape(task_id.ljust(width))}[/dim] │ {escape(line)}", highlight=False)

    def worker(task_id: str, number: int) -> None:
        try:
            with ApiClient(api.base_url, api.token) as own:
                for ev in own.log_stream(run_id, task_id, number):
                    if ev.event == "log.snapshot":
                        for line in ev.data.splitlines():
                            emit(task_id, line)
                    elif ev.event == "log":
                        emit(task_id, _live_log_line(ev.json()))
                    elif ev.event == "end":
                        break
        except (ApiClientError, ServerUnavailable):
            return

    def follow(task_id: str, number: int) -> None:
        if number < 1:
            return
        with lock:
            if (task_id, number) in followed:
                return
            followed.add((task_id, number))
        th = threading.Thread(target=worker, args=(task_id, number), daemon=True)
        th.start()
        workers.append(th)

    for tk in tasks:
        if tk["attempts"]:
            follow(tk["task_id"], tk["attempts"][-1]["number"])
    if api.get_run(run_id)["state"] not in TERMINAL_RUN:
        try:
            for ev in api.run_events(run_id, include_logs=False, replay=True):
                if ev.event in ("task.state", "attempt.state"):
                    p = ev.json()
                    if p.get("state") == "RUNNING":
                        follow(p["task_id"], int(p.get("attempt") or 0))
                elif ev.event == "run.state" and ev.json()["state"] in TERMINAL_RUN:
                    break
        except KeyboardInterrupt:
            raise typer.Exit(EXIT_OK) from None
    for th in workers:
        th.join(timeout=10)


@app.command()
def logs(
    run_id: str,
    task: Annotated[str | None, typer.Argument()] = None,
    attempt: Annotated[int | None, typer.Option("--attempt", "-a")] = None,
    tail: Annotated[int | None, typer.Option("--tail", "-n")] = None,
    follow: Annotated[bool, typer.Option("--follow", "-f")] = False,
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
) -> None:
    """Mostra os logs de uma tarefa (ou de todas) de um run; --follow acompanha em tempo real (sem passo
    indicado, segue todos ao mesmo tempo, com o nome do passo no início da linha)."""
    try:
        with _client(home, server, token) as api:
            data = api.get_run(run_id)
            tasks = [tk for tk in data["tasks"] if task is None or tk["task_id"] == task]
            if task is not None and not tasks:
                _fail(t("api.not_found.task", task_id=task, run_id=run_id))
            if follow and task is None and attempt is None:
                _follow_all(api, run_id, tasks)
                return
            for tk in tasks:
                if not tk["attempts"]:
                    console.print(t("cli.logs.no_attempts", task=tk["task_id"], state=tk["state"]))
                    continue
                n = attempt or tk["attempts"][-1]["number"]
                console.rule(f"{tk['task_id']} (tentativa {n}) {_style(tk['state'])}")
                if follow and tk["state"] not in TERMINAL_TASK:
                    for ev in api.log_stream(run_id, tk["task_id"], n):
                        if ev.event == "log.snapshot":
                            console.print(ev.data, markup=False, highlight=False)
                        elif ev.event == "log":
                            console.print(_live_log_line(ev.json()), markup=False, highlight=False)
                        elif ev.event == "end":
                            break
                else:
                    console.print(
                        api.logs(run_id, tk["task_id"], n, tail=tail), markup=False, highlight=False, end=""
                    )
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)


# ---------------------------------------------------------------------------- ir / export / import
@ir_app.command("schema")
def ir_schema() -> None:
    """Imprime o JSON Schema da definição de pipeline (IR)."""
    from pipeorc.ir import PipelineIR

    console.print_json(json.dumps(PipelineIR.json_schema(), ensure_ascii=False))


@app.command()
def export(
    name: str,
    fmt: Annotated[str, typer.Option("--format", "-f")] = "yaml",
    output: Annotated[Path | None, typer.Option("--output", "-o")] = None,
    version: Annotated[int | None, typer.Option("--version", "-v")] = None,
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
) -> None:
    """Exporta a definição de uma pipeline em YAML (padrão) ou JSON."""
    try:
        with _client(home, server, token) as api:
            text = api.export(name, fmt, version)
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    if output:
        output.write_text(text, encoding="utf-8")
        console.print(t("cli.export.saved", path=output))
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")


@app.command("import")
def import_(
    file: Path,
    home: HomeOpt = None,
    server: ServerOpt = None,
    token: TokenOpt = None,
) -> None:
    """Importa uma definição de pipeline (YAML ou JSON) e a registra como nova versão."""
    from pydantic import ValidationError

    from pipeorc.ir import PipelineIR, canonical_dict, from_yaml
    from pipeorc.ir.errors import validation_details

    if not file.exists():
        _fail(t("cli.register.missing", path=file), EXIT_USAGE)
    text = file.read_text(encoding="utf-8")
    try:
        ir = PipelineIR.model_validate_json(text) if file.suffix == ".json" else from_yaml(text)
    except ValidationError as e:
        problems = "\n".join(f"  - {d['field']}: {d['message']}" for d in validation_details(e))
        _fail(t("cli.import.invalid", path=file) + "\n" + problems)
    except Exception as e:  # noqa: BLE001 - YAML malformado
        _fail(t("cli.import.invalid", path=file) + f"\n  {e}")
    try:
        with _client(home, server, token) as api:
            res = api.register(canonical_dict(ir))
    except (ApiClientError, ServerUnavailable) as e:
        _handle(e)
    key = "cli.register.created" if res["created"] else "cli.register.unchanged"
    console.print(t(key, name=res["pipeline"]["name"], version=res["version"]["number"], file=file.name))


def main() -> None:
    """Ponto de entrada do comando `pipeorc`. D-1: com a saída num pipe que fecha antes do fim
    (`pipeorc runs | more`, `| head`), sai em silêncio em vez de mostrar um traceback."""
    try:
        app()
    except BrokenPipeError:
        _quiet_broken_pipe()
    except OSError as exc:
        # no Windows o pipe fechado chega como OSError [Errno 22]; só é o caso se o stdout morreu mesmo
        if exc.errno in (errno.EINVAL, errno.EPIPE) and _failed_writing_output(exc):
            _quiet_broken_pipe()
        raise


_WRITE_FUNCS = {"write", "flush", "write_text", "write_styled", "_write_buffer", "_check_buffer"}


def _failed_writing_output(exc: BaseException) -> bool:
    """O erro nasceu escrevendo na saída redirecionada (não num arquivo ou socket qualquer)?"""
    tb = exc.__traceback__
    if tb is None or sys.stdout.isatty():
        return False
    while tb.tb_next is not None:
        tb = tb.tb_next
    return tb.tb_frame.f_code.co_name in _WRITE_FUNCS


def _quiet_broken_pipe() -> None:
    # o Python ainda tentaria esvaziar o stdout na saída e falharia de novo: aponta para o nulo
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
    except (OSError, ValueError):
        pass
    sys.exit(EXIT_OK)


if __name__ == "__main__":
    main()
