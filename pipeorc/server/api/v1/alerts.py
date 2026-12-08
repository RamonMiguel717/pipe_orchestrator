"""Regras de alerta por pipeline e registro dos envios (S4-02, S4-03; DoR-11, DoR-12)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from pipeorc.server.api.errors import ApiError
from pipeorc.server.api.schemas import AlertChannelOut, AlertDeliveryOut, AlertRuleIn, AlertRuleOut
from pipeorc.server.api.v1.pipelines import _get
from pipeorc.server.deps import AppState, get_session, get_state
from pipeorc.server.storage import repo
from pipeorc.server.storage.models import AlertDelivery, AlertRule, Pipeline

router = APIRouter(tags=["alertas"])


def _rule(session: Session, pipe: Pipeline, rule_id: str) -> AlertRule:
    rule = session.get(AlertRule, rule_id)
    if rule is None or rule.pipeline_id != pipe.id:
        raise ApiError(404, "not_found", f"a regra de alerta '{rule_id}' não existe nesta pipeline")
    return rule


@router.get("/alert-channels", response_model=list[AlertChannelOut])
def list_channels(state: AppState = Depends(get_state)) -> list[AlertChannelOut]:
    """Canais disponíveis: `email`, `webhook` e os de plugin."""
    owners = {
        i.name: i.package for i in (state.plugins.infos if state.plugins else []) if i.group == "alerts"
    }
    assert state.alerts is not None
    return [AlertChannelOut(name=name, plugin=owners.get(name)) for name in sorted(state.alerts.channels)]


@router.get("/pipelines/{ref}/alerts", response_model=list[AlertRuleOut])
def list_rules(ref: str, session: Session = Depends(get_session)) -> list[AlertRuleOut]:
    pipe = _get(session, ref)
    rules = session.scalars(
        select(AlertRule).where(AlertRule.pipeline_id == pipe.id).order_by(AlertRule.created_at)
    ).all()
    return [AlertRuleOut.from_model(r) for r in rules]


@router.post("/pipelines/{ref}/alerts", response_model=AlertRuleOut, status_code=201)
def create_rule(
    ref: str, body: AlertRuleIn, session: Session = Depends(get_session), state: AppState = Depends(get_state)
) -> AlertRuleOut:
    """Regra "alertar em falha": quando um run desta pipeline termina em FAILED, envia pelo canal."""
    pipe = _get(session, ref)
    assert state.alerts is not None
    target = body.target.strip()
    problem = state.alerts.check_rule(body.channel, target)
    if problem is not None:
        raise ApiError(422, "alert_invalid", problem)
    rule = AlertRule(pipeline_id=pipe.id, channel=body.channel, target=target, enabled=body.enabled)
    session.add(rule)
    session.commit()
    return AlertRuleOut.from_model(rule)


@router.delete("/pipelines/{ref}/alerts/{rule_id}", status_code=204)
def delete_rule(ref: str, rule_id: str, session: Session = Depends(get_session)) -> Response:
    pipe = _get(session, ref)
    session.delete(_rule(session, pipe, rule_id))
    session.commit()
    return Response(status_code=204)


@router.post("/alerts/{rule_id}:test", response_model=AlertDeliveryOut)
async def test_rule(rule_id: str, state: AppState = Depends(get_state)) -> AlertDeliveryOut:
    """Envia agora um alerta de teste pela regra e devolve o resultado do envio."""
    assert state.alerts is not None
    with state.session_factory() as s:
        rule = s.get(AlertRule, rule_id)
        if rule is None:
            raise ApiError(404, "not_found", f"a regra de alerta '{rule_id}' não existe")
        pipe = s.get(Pipeline, rule.pipeline_id)
        assert pipe is not None
        event = state.alerts.test_event(pipe)
        channel, target = rule.channel, rule.target
    delivery = await state.alerts.deliver(rule_id, channel, target, event, None)
    return AlertDeliveryOut.from_model(delivery)


@router.get("/runs/{run_id}/alerts", response_model=list[AlertDeliveryOut])
def run_alerts(run_id: str, session: Session = Depends(get_session)) -> list[AlertDeliveryOut]:
    if repo.get_run(session, run_id) is None:
        raise ApiError(404, "not_found", f"o run '{run_id}' não existe")
    rows = session.scalars(
        select(AlertDelivery).where(AlertDelivery.run_id == run_id).order_by(AlertDelivery.created_at)
    ).all()
    return [AlertDeliveryOut.from_model(d) for d in rows]
