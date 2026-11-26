"""`python -m pipeorc.server [--home DIR] [--host H] [--port P]` — sobe o servidor com uvicorn."""

from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn

from pipeorc.server.config import load_settings
from pipeorc.server.main import create_app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m pipeorc.server")
    parser.add_argument("--home", type=Path, default=None)
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--log-level", default=None)
    args = parser.parse_args(argv)
    settings = load_settings(args.home, host=args.host, port=args.port, log_level=args.log_level)
    app = create_app(settings)
    uvicorn.run(
        app, host=settings.host, port=settings.port, log_level=settings.log_level.lower(), access_log=False
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
