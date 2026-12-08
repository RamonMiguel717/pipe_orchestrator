"""Aplicação FastAPI: API v1, interface estática, ciclo de vida do Engine."""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

import pipeorc
from pipeorc.i18n import t
from pipeorc.plugins.loader import PluginRegistry, load_plugins
from pipeorc.server.alerts.service import AlertService
from pipeorc.server.api.errors import install_error_handlers
from pipeorc.server.api.v1.router import protected, public
from pipeorc.server.config import Settings, load_settings
from pipeorc.server.deps import AppState
from pipeorc.server.engine.manager import RunManager
from pipeorc.server.events.bus import EventBus
from pipeorc.server.executors import DockerExecutor, LocalExecutor
from pipeorc.server.logging_setup import setup_logging
from pipeorc.server.scheduler.loop import Scheduler
from pipeorc.server.secrets import Vault
from pipeorc.server.services.triggers import TriggerService
from pipeorc.server.storage import repo
from pipeorc.server.storage.db import make_engine, make_session_factory, run_migrations

log = logging.getLogger("pipeorc.server")
STATIC_DIR = Path(__file__).parent / "static"


async def _remove_stale_containers(executor: DockerExecutor) -> None:
    try:
        removed = await asyncio.to_thread(executor.remove_stale_running)
    except Exception:  # noqa: BLE001 - Docker ausente ou parado: nada a limpar
        return
    if removed:
        log.warning(t("server.stale_containers", count=removed))


def create_app(settings: Settings | None = None, plugins: PluginRegistry | None = None) -> FastAPI:
    settings = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        setup_logging(settings.log_path, settings.log_level)
        settings.runs_dir.mkdir(parents=True, exist_ok=True)
        engine = make_engine(settings.db_url)
        log.info(t("server.migrations"))
        run_migrations(engine)
        factory = make_session_factory(engine)
        with factory() as session:
            repo.ensure_defaults(session)
            recovered = repo.mark_orphan_runs_failed(session, t("engine.server_restart"))
            resubmit = repo.pending_run_ids(session)
            session.commit()
        if recovered:
            log.warning(t("server.recovered", count=recovered))
        bus = EventBus()
        bus.bind_loop(asyncio.get_running_loop())
        vault = Vault(settings.secret_key_path)
        docker_executor = DockerExecutor(
            settings.home,
            memory=settings.docker_memory,
            cpus=settings.docker_cpus,
            keep_failed=settings.docker_keep_failed_containers,
        )
        # plugins: um plugin com erro fica de fora e aparece em /info e no doctor (S4-04)
        registry = plugins if plugins is not None else await asyncio.to_thread(load_plugins)
        executors: dict[str, Any] = {"local": LocalExecutor(settings.local_python), "docker": docker_executor}
        executors.update(registry.executors)
        manager = RunManager(settings, factory, bus, executors, vault, action_types=registry.action_types)
        scheduler = Scheduler(settings, factory, bus, manager)
        alerts = AlertService(settings, factory, vault, registry.alerts)
        manager.run_end_hooks.append(alerts.on_run_end)  # alertas de falha (S4-02)
        manager.run_end_hooks.append(TriggerService(factory, bus, manager).on_run_end)  # encadeamento (S4-11)
        app.state.pipeorc = AppState(
            settings=settings,
            session_factory=factory,
            bus=bus,
            run_manager=manager,
            scheduler=scheduler,
            vault=vault,
            boot_id=uuid.uuid4().hex,
            request_shutdown=getattr(app.state, "request_shutdown", None),
            plugins=registry,
            alerts=alerts,
        )
        for run_id in resubmit:  # runs que esperavam na fila antes do reinício (S2-10)
            manager.submit(run_id)
        await manager.start()
        await scheduler.start()
        # contêineres que ainda rodam são de um servidor anterior que morreu; sem bloquear a partida
        cleanup = asyncio.create_task(_remove_stale_containers(docker_executor))
        log.info(t("server.started", host=settings.host, port=settings.port))
        try:
            yield
        finally:
            cleanup.cancel()
            await scheduler.stop()
            await manager.stop()
            bus.close()
            engine.dispose()

    app = FastAPI(
        title="pipeorc API",
        version=pipeorc.__version__,
        description="API aberta do orquestrador (ADR-0008). Autenticação: Authorization: Bearer <token>.",
        openapi_url="/api/openapi.json",
        docs_url="/api/docs",
        redoc_url=None,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[f"http://127.0.0.1:{settings.port}", f"http://localhost:{settings.port}"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    install_error_handlers(app)
    app.include_router(public, prefix="/api/v1")
    app.include_router(protected, prefix="/api/v1")

    static_root = STATIC_DIR.resolve()

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(full_path: str):
        """Interface estática resolvida a cada requisição: um novo build não exige reiniciar o servidor."""
        if full_path.startswith("api/"):
            return JSONResponse(
                status_code=404,
                content={"error": {"code": "not_found", "message": t("api.no_route"), "details": []}},
            )
        index = static_root / "index.html"
        if not index.exists():
            return {
                "name": "pipeorc",
                "version": pipeorc.__version__,
                "docs": "/api/docs",
                "ui": t("ui.not_built"),
            }
        if full_path:
            candidate = (static_root / full_path).resolve()
            if candidate.is_relative_to(static_root) and candidate.is_file():
                return FileResponse(candidate)
            if full_path.startswith("assets/"):
                return JSONResponse(
                    status_code=404,
                    content={"error": {"code": "not_found", "message": t("api.no_route"), "details": []}},
                )
        return FileResponse(index)

    return app


# Depois de pedir para sair, o uvicorn espera as conexões abertas; os fluxos de eventos (SSE) da interface
# nunca fecham sozinhos, então sem limite o encerramento ficaria esperando para sempre.
GRACEFUL_SHUTDOWN_S = 3


def serve(settings: Settings) -> None:
    """Roda o servidor até ele ser encerrado (sinal, Ctrl+C ou pedido pela API em /system)."""
    app = create_app(settings)
    config = uvicorn.Config(
        app,
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
        access_log=False,
        timeout_graceful_shutdown=GRACEFUL_SHUTDOWN_S,
    )
    server = uvicorn.Server(config)

    def request_shutdown() -> None:
        server.should_exit = True

    app.state.request_shutdown = request_shutdown
    server.run()
