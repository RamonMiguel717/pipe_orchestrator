"""Log do próprio servidor: console + arquivo rotativo em <dados>/server.log."""

from __future__ import annotations

import logging
import logging.handlers
from pathlib import Path


def setup_logging(log_path: Path, level: str = "INFO") -> None:
    root = logging.getLogger("pipeorc")
    if getattr(root, "_pipeorc_configured", False):
        return
    root.setLevel(level.upper())
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    fh = logging.handlers.RotatingFileHandler(log_path, maxBytes=5_000_000, backupCount=3, encoding="utf-8")
    fh.setFormatter(fmt)
    root.addHandler(fh)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    root.addHandler(sh)
    root._pipeorc_configured = True  # type: ignore[attr-defined]
