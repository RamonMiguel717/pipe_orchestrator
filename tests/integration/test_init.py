"""S0-18 — pipeorc init: diretório, config.toml com token, idempotência, aviso de pasta sincronizada."""

from __future__ import annotations

import tomllib

from pipeorc.server.bootstrap import initialize
from pipeorc.server.security import hash_token
from pipeorc.server.storage import repo
from pipeorc.server.storage.db import make_engine, make_session_factory


def test_init_creates_everything_once(home):
    first = initialize(home)
    assert first.created and first.token and first.token.startswith("po_")
    assert (home / "config.toml").exists() and (home / "pipeorc.db").exists() and (home / "runs").is_dir()
    cfg = tomllib.loads((home / "config.toml").read_text(encoding="utf-8"))
    assert cfg["auth"]["token"] == first.token
    assert cfg["server"]["host"] == "127.0.0.1" and cfg["server"]["port"] == 7421

    second = initialize(home)
    assert not second.created and second.token is None
    cfg2 = tomllib.loads((home / "config.toml").read_text(encoding="utf-8"))
    assert cfg2 == cfg  # nada sobrescrito

    engine = make_engine(second.settings.db_url)
    with make_session_factory(engine)() as s:
        assert repo.find_active_token(s, hash_token(first.token)) is not None
        principal, project = repo.ensure_defaults(s)
        assert principal.name == "local" and project.name == "default"
    engine.dispose()


def test_init_warns_about_sync_folders(tmp_path, monkeypatch):
    home = tmp_path / "OneDrive" / "pipeorc"
    monkeypatch.setenv("PIPEORC_HOME", str(home))
    res = initialize(home)
    assert res.sync_warning is True
