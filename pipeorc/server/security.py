"""Autenticação por token Bearer (ADR-0008). Só o hash fica no banco."""

from __future__ import annotations

import hashlib
import secrets

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from pipeorc.i18n import t
from pipeorc.server.api.errors import ApiError
from pipeorc.server.deps import get_session
from pipeorc.server.storage import repo


def generate_token() -> str:
    return "po_" + secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def require_token(request: Request, session: Session = Depends(get_session)) -> str:
    """Devolve o id do principal autenticado ou levanta 401."""
    auth = request.headers.get("authorization", "")
    scheme, _, value = auth.partition(" ")
    if scheme.lower() != "bearer" or not value.strip():
        raise ApiError(401, "unauthorized", t("api.unauthorized"))
    token = repo.find_active_token(session, hash_token(value.strip()))
    if token is None:
        raise ApiError(401, "unauthorized", t("api.unauthorized"))
    repo.touch_token(session, token)
    request.state.token_id = token.id
    return token.principal_id
