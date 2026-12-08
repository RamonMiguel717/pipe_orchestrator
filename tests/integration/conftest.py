"""Servidor real (uvicorn em thread) sobre um diretório de dados temporário."""

from __future__ import annotations

import pathlib
import socket
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest
import uvicorn

from pipeorc.sdk.discovery import discover
from pipeorc.server.bootstrap import initialize
from pipeorc.server.config import Settings, load_settings
from pipeorc.server.main import GRACEFUL_SHUTDOWN_S, create_app
from tests.helpers.builder import PipelineBuilder

TERMINAL = {"SUCCESS", "FAILED", "CANCELLED"}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@dataclass
class ServerHandle:
    base_url: str
    token: str = field(repr=False)  # D-27: não aparece em mensagens de erro e logs
    home: pathlib.Path
    settings: Settings
    server: uvicorn.Server

    def client(self, token: str | None = "__default__") -> httpx.Client:
        headers = {}
        if token == "__default__":
            headers["Authorization"] = f"Bearer {self.token}"
        elif token:
            headers["Authorization"] = f"Bearer {token}"
        return httpx.Client(base_url=self.base_url + "/api/v1", headers=headers, timeout=30)


@pytest.fixture
def home(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    h = tmp_path / "home"
    monkeypatch.setenv("PIPEORC_HOME", str(h))
    monkeypatch.delenv("PIPEORC_PORT", raising=False)
    monkeypatch.delenv("PIPEORC_TOKEN", raising=False)
    return h


TEST_DEFAULTS: dict[str, Any] = {"retry_backoff_base_s": 0.2, "retry_backoff_max_s": 1.0}


def start_server(home: pathlib.Path, token: str, **overrides: Any) -> tuple[ServerHandle, threading.Thread]:
    port = overrides.pop("port", None) or free_port()  # porta fixa: religar "o mesmo" servidor (D-11)
    plugins = overrides.pop("plugins", None)  # registro de plugins pronto (S4-04); None = entry points reais
    settings = load_settings(home, port=port, **{**TEST_DEFAULTS, **overrides})
    app = create_app(settings, plugins=plugins)
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        access_log=False,
        timeout_graceful_shutdown=GRACEFUL_SHUTDOWN_S,  # como o servidor real: fecha os fluxos SSE abertos
    )
    server = uvicorn.Server(config)
    # como em pipeorc.server.main.serve: é por aqui que /system:stop e /system:restart encerram o servidor
    app.state.request_shutdown = lambda: setattr(server, "should_exit", True)
    thread = threading.Thread(target=server.run, daemon=True, name="uvicorn-test")
    thread.start()
    base_url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 20
    while time.time() < deadline:
        try:
            if httpx.get(base_url + "/api/v1/health", timeout=1).status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.1)
    else:
        raise RuntimeError("servidor de teste não subiu")
    return ServerHandle(base_url, token, home, settings, server), thread


def stop_server(handle: ServerHandle, thread: threading.Thread) -> None:
    handle.server.should_exit = True
    thread.join(15)


@pytest.fixture
def server_factory(home: pathlib.Path) -> Iterator[Any]:
    """Sobe servidores com configuração própria (ex.: run_timeout_s); todos param no fim do teste."""
    result = initialize(home)
    assert result.token is not None
    started: list[tuple[ServerHandle, threading.Thread]] = []

    def start(**overrides: Any) -> ServerHandle:
        handle, thread = start_server(home, result.token or "", **overrides)
        started.append((handle, thread))
        return handle

    def stop(handle: ServerHandle) -> None:
        for h, th in list(started):
            if h is handle:
                stop_server(h, th)
                started.remove((h, th))

    start.stop = stop  # type: ignore[attr-defined]
    try:
        yield start
    finally:
        for h, th in started:
            stop_server(h, th)


@pytest.fixture
def live_server(server_factory: Any) -> ServerHandle:
    return server_factory()


@pytest.fixture
def client(live_server: ServerHandle) -> Iterator[httpx.Client]:
    with live_server.client() as c:
        yield c


# ------------------------------------------------------------------ helpers
def register_ir(client: httpx.Client, ir: dict[str, Any]) -> dict[str, Any]:
    r = client.post("/pipelines:register", json=ir)
    assert r.status_code == 201, r.text
    return r.json()


def register_example(client: httpx.Client, exemplo_etl: pathlib.Path) -> dict[str, Any]:
    return register_ir(client, discover(exemplo_etl)["pipelines"][0])


def wait_run(client: httpx.Client, run_id: str, timeout: float = 90) -> dict[str, Any]:
    deadline = time.time() + timeout
    while time.time() < deadline:
        r = client.get(f"/runs/{run_id}")
        assert r.status_code == 200, r.text
        data = r.json()
        if data["state"] in TERMINAL:
            return data
        time.sleep(0.15)
    raise AssertionError(f"run {run_id} não terminou em {timeout}s: {data}")


def run_and_wait(
    client: httpx.Client, pipeline: str, params: dict | None = None, timeout: float = 90
) -> dict[str, Any]:
    r = client.post("/runs", json={"pipeline": pipeline, "params": params or {}})
    assert r.status_code == 202, r.text
    return wait_run(client, r.json()["id"], timeout)


def inline_pipeline(name: str, steps: list[tuple[str, str, str, dict]], **meta: Any) -> dict[str, Any]:
    """steps: (id, type, código, opções add_block). Atalho para pipelines de teste com código inline."""
    b = PipelineBuilder(name, **meta)
    for sid, stype, source, opts in steps:
        b.add_block(sid, stype, source, **opts)
    return b.to_ir().model_dump(mode="json")
