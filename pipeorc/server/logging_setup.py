"""Log do próprio servidor: console + arquivo rotativo em <dados>/server.log."""

from __future__ import annotations

import logging
import logging.handlers
import re
from pathlib import Path

_HOOK_TOKEN_RE = re.compile(r"(/hooks/[^/\s]+/)[^/\s?\"]+")


def mask_hook_token(text: str) -> str:
    """`/api/v1/hooks/vendas/ph_abc…` → `/api/v1/hooks/vendas/***` (o token do webhook é a credencial)."""
    return _HOOK_TOKEN_RE.sub(lambda m: m.group(1) + "***", text)


class HookTokenFilter(logging.Filter):
    """Mascara o token do webhook de entrada nos logs do uvicorn (DoR-13)."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = mask_hook_token(record.msg)
        if isinstance(record.args, tuple):
            record.args = tuple(mask_hook_token(a) if isinstance(a, str) else a for a in record.args)
        return True


def setup_logging(log_path: Path, level: str = "INFO") -> None:
    for name in ("uvicorn.access", "uvicorn.error"):
        logger = logging.getLogger(name)
        if not any(isinstance(f, HookTokenFilter) for f in logger.filters):
            logger.addFilter(HookTokenFilter())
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
