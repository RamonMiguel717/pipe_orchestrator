"""Operação do servidor pela API: estado, diagnóstico, parar, reiniciar e atualizar.

É o que o `pipeorc-menu.cmd` faz pelo terminal, exposto para a interface. Parar é o próprio servidor que
faz; reiniciar e atualizar ficam com um processo à parte (`pipeorc.maintenance`), criado logo antes de o
servidor sair.
"""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

import pipeorc
from pipeorc import maintenance
from pipeorc.doctor import (
    docker_ready,
    docker_status,
    orphan_containers,
    remove_containers,
    report_rows,
    run_checks,
)
from pipeorc.i18n import t
from pipeorc.server.api.errors import ApiError
from pipeorc.server.api.schemas import (
    DoctorCleanOut,
    DoctorOut,
    DoctorRow,
    MaintenanceOut,
    PipelineOut,
    SystemActionOut,
    SystemOut,
    UpdateInfo,
)
from pipeorc.server.deps import AppState, get_session, get_state
from pipeorc.server.storage import repo

router = APIRouter(tags=["sistema"])

# tempo para a resposta chegar a quem pediu antes de o servidor começar a sair
SHUTDOWN_DELAY_S = 0.5


def _update_info() -> UpdateInfo:
    root = maintenance.checkout_root()
    if root is None:
        return UpdateInfo(available=False, reason=t("system.update_unavailable"), repo=None, ui=False)
    ui = (root / "web" / "package.json").is_file() and maintenance.find_npm() is not None
    return UpdateInfo(available=True, reason="", repo=str(root), ui=ui)


def _maintenance_out(state: AppState, with_log: bool = False) -> MaintenanceOut | None:
    data = maintenance.read_state(state.settings.home)
    if data is None or not data.get("action"):
        return None
    return MaintenanceOut(
        action=str(data["action"]),
        state=str(data.get("state") or "failed"),
        step=str(data.get("step") or ""),
        message=str(data.get("message") or ""),
        notes=[str(n) for n in data.get("notes") or []],
        started_at=data.get("started_at"),
        finished_at=data.get("finished_at"),
        log=maintenance.read_log(state.settings.home) if with_log else None,
    )


@router.get("/system", response_model=SystemOut)
def system(state: AppState = Depends(get_state)) -> SystemOut:
    from pipeorc.server.main import STATIC_DIR

    s = state.settings
    return SystemOut(
        version=pipeorc.__version__,
        boot_id=state.boot_id,
        pid=os.getpid(),
        started_at=state.started_at.isoformat(timespec="seconds"),
        url=s.base_url,
        data_dir=str(s.home),
        python=sys.executable,
        local_python=s.local_python,
        active_runs=len(state.run_manager.active_run_ids),
        pending_runs=len(state.run_manager.pending_run_ids),
        controllable=state.request_shutdown is not None,
        ui_built=(STATIC_DIR / "index.html").is_file(),
        update=_update_info(),
        maintenance=_maintenance_out(state),
    )


@router.get("/system/maintenance", response_model=MaintenanceOut | None)
def last_maintenance(state: AppState = Depends(get_state)) -> MaintenanceOut | None:
    """Última operação de manutenção (parar, reiniciar, atualizar), com o fim do registro dela."""
    return _maintenance_out(state, with_log=True)


# ------------------------------------------------------------------ diagnóstico (o `pipeorc doctor`)
def project_dirs(session: Session) -> list[Path]:
    """Pastas dos arquivos das pipelines registradas (o executor Docker as monta no contêiner)."""
    project = repo.default_project(session)
    dirs: list[Path] = []
    for pipe in repo.list_pipelines(session, project.id):
        source = PipelineOut.from_model(pipe).source_path
        if source:
            dirs.append(Path(source).parent)
    return dirs


@router.get("/system/doctor", response_model=DoctorOut)
def doctor(state: AppState = Depends(get_state), session: Session = Depends(get_session)) -> DoctorOut:
    s = state.settings
    checks = run_checks(s.home, s.host, s.port, project_dirs(session), plugins=state.plugins)
    orphans = None
    if docker_ready(checks):
        try:
            orphans = orphan_containers(s.home, True)
        except Exception:  # noqa: BLE001 - o Docker caiu entre uma chamada e outra: a linha não aparece
            orphans = None
    rows = report_rows(
        checks,
        base_url=s.base_url,
        server_version=pipeorc.__version__,
        has_token=bool(s.token),
        orphans=orphans,
        cli_hint=False,
    )
    return DoctorOut(rows=[DoctorRow(**row) for row in rows], orphans=len(orphans or []))


@router.post("/system/doctor:clean", response_model=DoctorCleanOut)
def doctor_clean(state: AppState = Depends(get_state)) -> DoctorCleanOut:
    """Remove os contêineres do pipeorc sem run ativo (o `pipeorc doctor --clean`)."""
    try:
        orphans = orphan_containers(state.settings.home, True)
        removed = remove_containers([c.id for c in orphans])
    except Exception:  # noqa: BLE001 - qualquer falha do SDK do Docker vira a mensagem do diagnóstico
        raise ApiError(409, "docker_unavailable", docker_status().message) from None
    return DoctorCleanOut(removed=removed)


# ------------------------------------------------------------------ parar, reiniciar, atualizar
def _ready_to_act(state: AppState) -> None:
    if state.request_shutdown is None:
        raise ApiError(409, "not_controllable", t("system.not_controllable"))
    current = maintenance.read_state(state.settings.home)
    if current is not None and current.get("state") == "running":
        raise ApiError(409, "maintenance_running", t("system.maintenance_running"))


def _shutdown_soon(state: AppState) -> None:
    assert state.request_shutdown is not None
    timer = threading.Timer(SHUTDOWN_DELAY_S, state.request_shutdown)
    timer.daemon = True
    timer.start()


def _forget_pid(state: AppState) -> None:
    """Apaga o server.pid quando ele é deste servidor: depois de parar, o número pode ir para outro processo,
    e um `pipeorc server stop` posterior o mataria. No Windows o arquivo guarda o PID do lançador do venv,
    que é o pai deste processo."""
    path = state.settings.pid_path
    try:
        pid = int(path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return
    if pid in (os.getpid(), os.getppid()):
        try:
            path.unlink()
        except OSError:
            pass


def _spawn(action: str, state: AppState) -> None:
    s = state.settings
    try:
        maintenance.spawn(
            action,
            home=s.home,
            host=s.host,
            port=s.port,
            server_pid=os.getpid(),
            boot_id=state.boot_id,
            repo=maintenance.checkout_root() if action == "update" else None,
        )
    except OSError as e:
        maintenance.write_state(s.home, state="failed", message=str(e), finished_at=maintenance.now_iso())
        raise ApiError(500, "maintenance_failed", t("system.spawn_failed", reason=str(e))) from None


@router.post("/system:stop", response_model=SystemActionOut, status_code=202)
def stop(state: AppState = Depends(get_state)) -> SystemActionOut:
    """Encerra o servidor. Para ligar de novo: `pipeorc server start --detach` ou o `pipeorc-menu.cmd`."""
    _ready_to_act(state)
    now = maintenance.now_iso()
    maintenance.write_state(
        state.settings.home,
        replace=True,
        action="stop",
        state="done",
        step="",
        message=t("maintenance.done.stop"),
        notes=[],
        started_at=now,
        finished_at=now,
        boot_id=state.boot_id,
        helper_pid=None,
    )
    _forget_pid(state)
    _shutdown_soon(state)
    return SystemActionOut(action="stop", boot_id=state.boot_id)


@router.post("/system:restart", response_model=SystemActionOut, status_code=202)
def restart(state: AppState = Depends(get_state)) -> SystemActionOut:
    """Encerra o servidor e o liga de novo (carrega mudanças no código do pipeorc e no config.toml)."""
    _ready_to_act(state)
    _spawn("restart", state)
    _shutdown_soon(state)
    return SystemActionOut(action="restart", boot_id=state.boot_id)


@router.post("/system:update", response_model=SystemActionOut, status_code=202)
def update(state: AppState = Depends(get_state)) -> SystemActionOut:
    """Para o servidor, reinstala dependências e pacote, refaz a interface e liga de novo."""
    _ready_to_act(state)
    if maintenance.checkout_root() is None:
        raise ApiError(409, "update_unavailable", t("system.update_unavailable"))
    _spawn("update", state)
    _shutdown_soon(state)
    return SystemActionOut(action="update", boot_id=state.boot_id)
