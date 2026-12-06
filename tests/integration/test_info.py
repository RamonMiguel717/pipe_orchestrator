"""S1-12 — /api/v1/info expõe o estado dos executores (o mesmo do doctor)."""

from __future__ import annotations

from pipeorc.server.executors import DockerExecutor, ExecutorHealth


def test_info_lists_local_and_docker(client):
    info = client.get("/info").json()
    kinds = {e["kind"]: e for e in info["executors"]}
    assert set(kinds) == {"local", "docker"}
    assert kinds["local"]["status"] == "ready"
    assert kinds["docker"]["status"] in ("ready", "not_running", "not_installed", "unknown")
    assert kinds["docker"]["message"]


def test_info_shows_reason_when_docker_is_down(monkeypatch, client):
    msg = "Docker não está instalado nesta máquina."
    monkeypatch.setattr(
        DockerExecutor, "_health_sync", lambda self: ExecutorHealth("docker", "not_installed", msg, {})
    )
    docker = next(e for e in client.get("/info").json()["executors"] if e["kind"] == "docker")
    assert (docker["status"], docker["message"]) == ("not_installed", msg)
