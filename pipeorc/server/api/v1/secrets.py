"""Segredos (S2-11): só escrita e listagem de nomes; o valor nunca é devolvido."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from pipeorc.i18n import t
from pipeorc.server.api.errors import ApiError
from pipeorc.server.api.schemas import SecretOut, SecretSet
from pipeorc.server.deps import AppState, get_session, get_state
from pipeorc.server.secrets import SECRET_NAME_RE
from pipeorc.server.storage import repo
from pipeorc.server.storage.models import Secret

router = APIRouter(tags=["segredos"])


def _out(s: Secret) -> SecretOut:
    return SecretOut(name=s.name, created_at=repo.iso(s.created_at), updated_at=repo.iso(s.updated_at))


@router.get("/secrets", response_model=list[SecretOut])
def list_secrets(session: Session = Depends(get_session)) -> list[SecretOut]:
    project = repo.default_project(session)
    return [_out(s) for s in repo.list_secrets(session, project.id)]


@router.put("/secrets/{name}", response_model=SecretOut)
def set_secret(
    name: str,
    body: SecretSet,
    response: Response,
    session: Session = Depends(get_session),
    state: AppState = Depends(get_state),
) -> SecretOut:
    if not SECRET_NAME_RE.match(name):
        raise ApiError(422, "validation_error", t("api.secret.bad_name", name=name))
    project = repo.default_project(session)
    secret, created = repo.upsert_secret(session, project.id, name, state.vault.encrypt(body.value))
    session.commit()
    response.status_code = 201 if created else 200
    return _out(secret)


@router.delete("/secrets/{name}", status_code=204)
def delete_secret(name: str, session: Session = Depends(get_session)) -> Response:
    project = repo.default_project(session)
    secret = repo.get_secret(session, project.id, name)
    if secret is None:
        raise ApiError(404, "not_found", t("api.not_found.secret", name=name))
    repo.delete_secret(session, secret)
    session.commit()
    return Response(status_code=204)
