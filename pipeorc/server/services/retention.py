"""Retenção de histórico (S2-17): remove runs terminados e os diretórios das tentativas."""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from pipeorc.server.config import Settings
from pipeorc.server.storage import repo
from pipeorc.server.storage.models import utcnow


@dataclass
class PruneResult:
    count: int
    run_ids: list[str] = field(default_factory=list)
    freed_bytes: int = 0
    dry_run: bool = False


def _dir_size(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def prune(
    session: Session,
    settings: Settings,
    *,
    days: int | None,
    keep: int | None,
    dry_run: bool,
    now: datetime | None = None,
) -> PruneResult:
    now = now or utcnow()
    project = repo.default_project(session)
    older_than = now - timedelta(days=days) if days else None
    runs = repo.prune_candidates(session, project.id, older_than=older_than, keep_per_pipeline=keep)
    dirs = [settings.runs_dir / r.id for r in runs]
    freed = sum(_dir_size(d) for d in dirs)
    result = PruneResult(count=len(runs), run_ids=[r.id for r in runs], freed_bytes=freed, dry_run=dry_run)
    if dry_run or not runs:
        return result
    repo.delete_runs(session, runs)
    for d in dirs:
        shutil.rmtree(d, ignore_errors=True)
    return result
