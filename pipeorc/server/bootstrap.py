"""`pipeorc init`: diretório de dados, config.toml com token, banco migrado, principal e projeto padrão."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pipeorc.doctor import is_sync_folder
from pipeorc.server.config import Settings, load_settings, write_config
from pipeorc.server.security import generate_token, hash_token
from pipeorc.server.storage import repo
from pipeorc.server.storage.db import make_engine, make_session_factory, run_migrations


@dataclass
class InitResult:
    settings: Settings
    created: bool
    token: str | None  # só quando recém-criado
    sync_warning: bool


def initialize(home: Path | None = None, **overrides) -> InitResult:
    settings = load_settings(home, **overrides)
    created = not settings.config_path.exists()
    settings.home.mkdir(parents=True, exist_ok=True)
    settings.runs_dir.mkdir(exist_ok=True)

    new_token: str | None = None
    if created:
        new_token = generate_token()
        settings.token = new_token
        write_config(settings)

    engine = make_engine(settings.db_url)
    run_migrations(engine)
    factory = make_session_factory(engine)
    with factory() as session:
        principal, _project = repo.ensure_defaults(session)
        if new_token is not None:
            repo.create_token(session, principal.id, hash_token(new_token), label="cli")
        elif settings.token and repo.find_token_by_hash(session, hash_token(settings.token)) is None:
            # config.toml tem token mas o banco não (ex.: banco recriado): regrava o hash.
            # Token revogado não é recriado: use `pipeorc token reset`.
            repo.create_token(session, principal.id, hash_token(settings.token), label="cli")
        session.commit()
    engine.dispose()
    return InitResult(
        settings=settings, created=created, token=new_token, sync_warning=is_sync_folder(settings.home)
    )
