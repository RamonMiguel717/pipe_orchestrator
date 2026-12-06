"""S1-12 e S1-04 na interface: indicador do Docker no cabeçalho (com motivo) e progresso do download."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from pipeorc.server.executors import DockerExecutor, ExecutorHealth
from tests.e2e.conftest import open_ui, skip_without_ui
from tests.integration.conftest import inline_pipeline, register_ir, wait_run

skip_without_ui()
pytestmark = pytest.mark.e2e

PARADO = "Docker Desktop está instalado mas não está em execução. Abra-o e tente de novo."


def test_header_shows_reason_when_docker_is_down(monkeypatch, live_server, page: Page):
    monkeypatch.setattr(
        DockerExecutor, "_health_sync", lambda self: ExecutorHealth("docker", "not_running", PARADO, {})
    )
    open_ui(page, live_server)
    item = page.get_by_test_id("executor-docker")
    expect(item).to_contain_text("Docker")
    expect(item).to_contain_text("parado")
    reason = page.get_by_test_id("executor-reason-docker")
    expect(reason).to_be_hidden()
    item.get_by_text("parado").click()
    expect(reason).to_be_visible()
    expect(reason).to_have_text(PARADO)


@pytest.mark.docker
def test_header_shows_docker_ready(live_server, page: Page):
    open_ui(page, live_server)
    expect(page.get_by_test_id("executor-docker")).to_contain_text("pronto")
    expect(page.get_by_test_id("executor-reason-docker")).to_have_count(0)


@pytest.mark.docker
def test_pull_progress_on_run_page(live_server, client, page: Page):
    import docker
    import docker.errors

    image = "busybox:1.36"
    try:
        docker.from_env().images.remove(image, force=True)
    except docker.errors.ImageNotFound:
        pass
    ir = inline_pipeline(
        "puxa_ui",
        [
            ("espera", "step", "import time\ndef espera():\n    time.sleep(4)\n", {}),
            (
                "baixa",
                "container",
                "",
                {
                    "after": ["espera"],
                    "executor": {"kind": "docker", "image": image},
                    "params": {"command": "echo pronto"},
                },
            ),
        ],
    )
    register_ir(client, ir)
    run_id = client.post("/runs", json={"pipeline": "puxa_ui"}).json()["id"]
    open_ui(page, live_server, f"/runs/{run_id}")
    progress = page.get_by_test_id("pull-baixa")
    expect(progress).to_be_visible(timeout=30_000)
    expect(progress).to_contain_text(f"Baixando a imagem {image}")
    assert wait_run(client, run_id, timeout=120)["state"] == "SUCCESS"
    expect(progress).to_be_hidden(timeout=15_000)
    page.get_by_test_id("task-row-baixa").click()
    expect(page.get_by_text(f"Imagem {image} baixada em")).to_be_visible(timeout=15_000)
