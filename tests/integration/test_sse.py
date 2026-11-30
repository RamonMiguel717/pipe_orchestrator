"""S0-24 — SSE: eventos de transição com id incremental; stream de logs antes do fim do passo."""

from __future__ import annotations

import json
import threading
import time

import httpx

from tests.integration.conftest import inline_pipeline, register_ir, wait_run

SLOW = [
    (
        "lento",
        "step",
        "import time\ndef lento():\n    for i in range(4):\n"
        "        print(f'linha {i}', flush=True)\n        time.sleep(0.4)\n    return 'fim'\n",
        {},
    )
]


def _parse_sse(text: str) -> list[dict]:
    events = []
    for block in text.split("\n\n"):
        ev: dict = {}
        for line in block.splitlines():
            if line.startswith("id: "):
                ev["id"] = int(line[4:])
            elif line.startswith("event: "):
                ev["event"] = line[7:]
            elif line.startswith("data: "):
                ev.setdefault("data", []).append(line[6:])
        if ev:
            events.append(ev)
    return events


def _saw_run_success(text: str) -> bool:
    for e in _parse_sse(text):
        if e.get("event") == "run.state" and e.get("data"):
            try:
                if json.loads(e["data"][0]).get("state") == "SUCCESS":
                    return True
            except json.JSONDecodeError:
                continue
    return False


def test_global_events_have_incremental_ids(live_server, client):
    register_ir(client, inline_pipeline("evt", SLOW))
    collected: list[str] = []
    stop = threading.Event()

    def listen():
        with httpx.stream(
            "GET",
            live_server.base_url + "/api/v1/events",
            headers={"Authorization": f"Bearer {live_server.token}"},
            timeout=httpx.Timeout(30, read=30),
        ) as resp:
            buf = ""
            for chunk in resp.iter_text():
                buf += chunk
                collected.append(chunk)
                if stop.is_set() or _saw_run_success(buf):
                    break

    th = threading.Thread(target=listen, daemon=True)
    th.start()
    time.sleep(0.5)
    run_id = client.post("/runs", json={"pipeline": "evt"}).json()["id"]
    wait_run(client, run_id)
    th.join(15)
    stop.set()

    events = [e for e in _parse_sse("".join(collected)) if "id" in e]
    ids = [e["id"] for e in events]
    assert ids and ids == sorted(ids) and len(set(ids)) == len(ids)
    kinds = {e["event"] for e in events}
    assert {"run.state", "task.state", "attempt.state"} <= kinds
    assert "log" not in kinds  # logs só com include_logs=true
    payloads = [json.loads(e["data"][0]) for e in events]
    assert any(
        p["kind"] == "run.state" and p["state"] == "SUCCESS" and p["run_id"] == run_id for p in payloads
    )


def test_log_stream_delivers_lines_before_task_ends(live_server, client):
    register_ir(client, inline_pipeline("logs", SLOW))
    run_id = client.post("/runs", json={"pipeline": "logs"}).json()["id"]
    # espera a tentativa 1 existir
    deadline = time.time() + 20
    while time.time() < deadline:
        tasks = client.get(f"/runs/{run_id}/tasks").json()
        if tasks[0]["attempts"]:
            break
        time.sleep(0.05)
    first_line_at = None
    end_at = None
    with httpx.stream(
        "GET",
        f"{live_server.base_url}/api/v1/runs/{run_id}/tasks/lento/attempts/1/logs/stream",
        headers={"Authorization": f"Bearer {live_server.token}"},
        timeout=httpx.Timeout(30, read=30),
    ) as resp:
        assert resp.headers["content-type"].startswith("text/event-stream")
        buf = ""
        for chunk in resp.iter_text():
            buf += chunk
            if first_line_at is None and "linha " in buf:
                first_line_at = time.time()
            if "event: end" in buf:
                end_at = time.time()
                break
    assert first_line_at is not None and end_at is not None
    assert end_at - first_line_at > 0.5, "as linhas deveriam chegar antes de a tarefa terminar"
    final = wait_run(client, run_id)
    assert final["state"] == "SUCCESS"

    # tentativa já terminada: snapshot + end imediatos
    with httpx.stream(
        "GET",
        f"{live_server.base_url}/api/v1/runs/{run_id}/tasks/lento/attempts/1/logs/stream",
        headers={"Authorization": f"Bearer {live_server.token}"},
        timeout=10,
    ) as resp:
        text = "".join(resp.iter_text())
    events = _parse_sse(text)
    assert events[0]["event"] == "log.snapshot" and any("linha 3" in d for d in events[0]["data"])
    assert events[-1]["event"] == "end" and events[-1]["data"] == ["SUCCESS"]


def test_run_events_stream_ends_with_terminal_state(live_server, client):
    register_ir(client, inline_pipeline("re", SLOW))
    run_id = client.post("/runs", json={"pipeline": "re"}).json()["id"]
    with httpx.stream(
        "GET",
        f"{live_server.base_url}/api/v1/runs/{run_id}/events",
        headers={"Authorization": f"Bearer {live_server.token}"},
        timeout=httpx.Timeout(30, read=30),
    ) as resp:
        text = "".join(resp.iter_text())
    events = _parse_sse(text)
    assert events[-1]["event"] == "end" and events[-1]["data"] == ["SUCCESS"]
    assert all(e.get("event") != "log" for e in events)


def test_events_filter_accepts_pipeline_name(live_server, client):
    register_ir(client, inline_pipeline("por_nome", SLOW))
    pipe_id = client.get("/pipelines/por_nome").json()["id"]
    run_id = client.post("/runs", json={"pipeline": "por_nome"}).json()["id"]
    wait_run(client, run_id)
    for ref in ("por_nome", pipe_id):
        with httpx.stream(
            "GET",
            live_server.base_url + "/api/v1/events",
            params={"pipeline": ref},
            headers={"Authorization": f"Bearer {live_server.token}", "Last-Event-ID": "0"},
            timeout=httpx.Timeout(10, read=10),
        ) as resp:
            buf = ""
            for chunk in resp.iter_text():
                buf += chunk
                if _saw_run_success(buf):
                    break
        assert run_id in buf
    missing = client.get("/events", params={"pipeline": "nao_existe"})
    assert missing.status_code == 404
