"""Tokens da API (S2-15): criar (valor exibido uma única vez), listar e revogar. Só o hash fica no banco."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from pipeorc.i18n import t
from pipeorc.server.api.errors import ApiError
from pipeorc.server.api.schemas import TokenCreate, TokenCreated, TokenOut
from pipeorc.server.deps import get_session
from pipeorc.server.security import generate_token, hash_token
from pipeorc.server.storage import repo
from pipeorc.server.storage.models import ApiToken

router = APIRouter(tags=["tokens"])


def _out(tok: ApiToken, current_id: str | None) -> TokenOut:
    return TokenOut(
        id=tok.id,
        label=tok.label,
        created_at=repo.iso(tok.created_at),
        last_used_at=repo.iso(tok.last_used_at),
        revoked_at=repo.iso(tok.revoked_at),
        current=tok.id == current_id,
    )


@router.get("/tokens", response_model=list[TokenOut])
def list_tokens(request: Request, include_revoked: bool = False, session: Session = Depends(get_session)):
    current = getattr(request.state, "token_id", None)
    return [_out(tok, current) for tok in repo.list_tokens(session, include_revoked)]


@router.post("/tokens", response_model=TokenCreated, status_code=201)
def create_token(
    request: Request, body: TokenCreate, session: Session = Depends(get_session)
) -> TokenCreated:
    principal, _ = repo.ensure_defaults(session)
    value = generate_token()
    tok = repo.create_token(session, principal.id, hash_token(value), label=body.label)
    session.commit()
    base = _out(tok, getattr(request.state, "token_id", None))
    return TokenCreated(**base.model_dump(), token=value)


@router.post("/tokens/{token_id}:revoke", response_model=TokenOut)
def revoke_token(request: Request, token_id: str, session: Session = Depends(get_session)) -> TokenOut:
    tok = repo.get_token(session, token_id)
    if tok is None:
        raise ApiError(404, "not_found", t("api.not_found.token", token_id=token_id))
    repo.revoke_token(session, tok)
    session.commit()
    return _out(tok, getattr(request.state, "token_id", None))
