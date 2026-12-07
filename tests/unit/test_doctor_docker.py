"""Diagnóstico do Docker sem esperar à toa (achado em 2026-12-07, Docker Desktop travado)."""

from __future__ import annotations

import time

from pipeorc.doctor import docker_status


def test_timeout_means_no_response_and_skips_the_second_ping(monkeypatch):
    import docker

    def never(*_a, **_kw):
        raise AssertionError("ping=False não pode falar com o motor")

    monkeypatch.setattr(docker, "from_env", never)
    started = time.monotonic()
    d = docker_status(ping=False, sdk_error="NpipeHTTPConnectionPool(...): Read timed out. (read timeout=20)")
    assert time.monotonic() - started < 15  # só o `wsl --status`, com tempo limite próprio
    assert d.status == "not_running"
    assert d.message.startswith("O Docker não respondeu")
    assert "timed out" in d.data["sdk_error"]


def test_ping_failure_is_classified(monkeypatch):
    import docker

    class Dead:
        def ping(self):
            raise ConnectionError("Read timed out.")

    monkeypatch.setattr(docker, "from_env", lambda **_kw: Dead())
    d = docker_status()
    assert d.status == "not_running" and "não respondeu" in d.message


# ------------------------------------------------------------------ D-22: pastas compartilhadas (opção A)
import json  # noqa: E402
import platform  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402

from pipeorc.doctor import docker_file_sharing  # noqa: E402

windows_only = pytest.mark.skipif(platform.system() != "Windows", reason="Docker Desktop no Windows")


def _settings(tmp_path: Path, **values) -> Path:
    folder = tmp_path / "Docker"
    folder.mkdir()
    (folder / "settings-store.json").write_text(json.dumps(values), encoding="utf-8")
    return folder


@windows_only
def test_sharing_warns_about_each_folder_outside_the_list(tmp_path):
    folder = _settings(tmp_path, WslEngineEnabled=False, FilesharingDirectories=[r"C:\Users\fulano"])
    check = docker_file_sharing(
        [Path("C:/Users/fulano/pipeorc-data"), Path("D:/projetos/vendas"), Path("d:/Projetos/Vendas")],
        wsl_available=False,
        settings_dir=folder,
    )
    assert check is not None and check.status == "warn"
    assert check.data["missing"] == [str(Path("D:/projetos/vendas"))], "pasta repetida aparece uma vez só"
    assert "File sharing" in check.message and str(Path("D:/projetos/vendas")) in check.message


@windows_only
def test_sharing_ok_when_a_parent_is_shared(tmp_path):
    folder = _settings(tmp_path, wslEngineEnabled=False, filesharingDirectories=[r"C:\Users", "D:/"])
    check = docker_file_sharing(
        [Path("C:/Users/fulano/pipeorc-data"), Path("D:/projetos/vendas")],
        wsl_available=True,
        settings_dir=folder,
    )
    assert check is not None and check.status == "ok"


@windows_only
def test_sharing_not_reported_with_wsl2_engine(tmp_path):
    explicit = _settings(tmp_path, WslEngineEnabled=True)
    assert docker_file_sharing([Path("D:/x")], wsl_available=False, settings_dir=explicit) is None
    # sem a chave, vale o padrão do Docker Desktop: WSL2 quando o WSL existe
    empty = tmp_path / "vazio"
    empty.mkdir()
    assert docker_file_sharing([Path("D:/x")], wsl_available=True, settings_dir=empty) is None
    no_wsl = docker_file_sharing([Path("D:/x")], wsl_available=False, settings_dir=empty)
    assert no_wsl is not None and no_wsl.status == "warn"


@windows_only
def test_sharing_prefix_is_not_a_parent(tmp_path):
    from pipeorc.doctor import _covered

    assert not _covered(Path("C:/Users/fulano2/x"), [r"C:\Users\fulano"])
    assert _covered(Path("C:/Users/fulano/x"), ["C:/Users/fulano/"])
