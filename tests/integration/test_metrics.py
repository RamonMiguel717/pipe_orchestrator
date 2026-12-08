"""S4-01 — métricas por pipeline e Visão geral (DoR-15): taxa de sucesso sobre sucesso + falha, duração
p50/p95 só dos runs com sucesso (posto mais próximo), fila e rodando, e as 10 últimas falhas."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from pipeorc.server.storage import repo
from pipeorc.server.storage.db import make_engine, make_session_factory
from pipeorc.server.storage.models import Run
from tests.integration.conftest import inline_pipeline, register_ir, run_and_wait

OK = "def a():\n    return 1\n"
FAIL = "def a():\n    raise RuntimeError('quebrou')\n"


def test_percentile_nearest_rank():
    assert repo.percentile([], 0.5) is None
    assert repo.percentile([7.0], 0.95) == 7.0
    values = [float(v) for v in range(1, 21)]  # 1..20
    assert repo.percentile(values, 0.5) == 10.0
    assert repo.percentile(values, 0.95) == 19.0
    assert repo.percentile([3.0, 1.0, 2.0], 0.5) == 2.0


def test_pipeline_metrics_and_overview(live_server, client):
    register_ir(client, inline_pipeline("boa", [("a", "step", OK, {})]))
    register_ir(client, inline_pipeline("ruim", [("a", "step", FAIL, {})]))
    register_ir(client, inline_pipeline("nova", [("a", "step", OK, {})]))

    empty = client.get("/pipelines/nova/metrics").json()
    assert empty["last"] == 0 and empty["success_rate"] is None and empty["p50_s"] is None
    assert empty["last_run_id"] is None

    for _ in range(3):
        assert run_and_wait(client, "boa")["state"] == "SUCCESS"
    failed = [run_and_wait(client, "ruim") for _ in range(2)]
    assert {r["state"] for r in failed} == {"FAILED"}

    m = client.get("/pipelines/boa/metrics").json()
    assert (m["last"], m["success"], m["failed"], m["cancelled"]) == (3, 3, 0, 0)
    assert m["success_rate"] == 1.0
    assert m["p50_s"] is not None and m["p95_s"] >= m["p50_s"] > 0
    assert m["queued"] == 0 and m["running"] == 0 and m["last_run_state"] == "SUCCESS"

    limited = client.get("/pipelines/boa/metrics", params={"last": 2}).json()
    assert limited["last"] == 2
    assert client.get("/pipelines/boa/metrics", params={"last": 0}).status_code == 422
    assert client.get("/pipelines/fantasma/metrics").status_code == 404

    ruim = client.get("/pipelines/ruim/metrics").json()
    assert ruim["success_rate"] == 0.0 and ruim["p50_s"] is None, "duração só conta runs com sucesso"

    overview = client.get("/metrics").json()
    assert {p["pipeline"] for p in overview["pipelines"]} == {"boa", "ruim", "nova"}
    assert [f["id"] for f in overview["recent_failures"]] == [failed[1]["id"], failed[0]["id"]]
    assert overview["recent_failures"][0]["pipeline"] == "ruim"
    assert overview["recent_failures"][0]["error"] == "tarefa(s) com falha: a"


def test_durations_and_rate_from_known_runs(live_server, client):
    """Durações controladas direto no banco: 10 runs com sucesso de 1 a 10 s, 2 falhas e 1 cancelado."""
    register_ir(client, inline_pipeline("medida", [("a", "step", OK, {})]))
    for _ in range(13):
        run_and_wait(client, "medida")
    engine = make_engine(live_server.settings.db_url)
    with make_session_factory(engine)() as session:
        pipe = repo.get_pipeline(session, repo.default_project(session).id, "medida")
        assert pipe is not None
        runs = session.scalars(select(Run).where(Run.pipeline_id == pipe.id).order_by(Run.created_at)).all()
        for i, run in enumerate(runs):
            assert run.started_at is not None
            run.finished_at = run.started_at + timedelta(seconds=i + 1)
            run.state = "SUCCESS" if i < 10 else ("FAILED" if i < 12 else "CANCELLED")
        session.commit()
    engine.dispose()
    m = client.get("/pipelines/medida/metrics").json()
    assert (m["success"], m["failed"], m["cancelled"]) == (10, 2, 1)
    assert m["success_rate"] == 10 / 12, "cancelados ficam fora da taxa"
    assert m["p50_s"] == 5.0 and m["p95_s"] == 10.0
