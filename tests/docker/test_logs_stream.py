"""S1-05 — logs do contêiner em streaming: a primeira linha chega antes do fim; horários preservados."""

from __future__ import annotations

import itertools
import time

import pytest

from tests.docker.conftest import LogSink, make_ctx

pytestmark = pytest.mark.docker

SRC = """
import time
def falar():
    for i in range(3):
        print(f"linha {i}", flush=True)
        time.sleep(1)
    return "fim"
"""


async def test_logs_arrive_while_running(tmp_path, executor):
    ctx = make_ctx(tmp_path, SRC, "falar")
    logs = LogSink()
    t0 = time.time()
    result = await executor.run(ctx, logs)
    t_end = time.time()
    assert result.ok, logs.text
    user = [
        (line, stamp) for line, stamp in zip(logs.lines, logs.stamps, strict=True) if line.startswith("linha")
    ]
    assert [line for line, _ in user] == ["linha 0", "linha 1", "linha 2"]
    first, last = user[0][1], user[-1][1]
    assert t_end - first > 1.5, "a primeira linha chegou só no fim do passo"
    assert last - first > 1.5, "as linhas chegaram juntas: os horários não refletem quando foram escritas"
    assert first > t0
    gaps = [b - a for (_, a), (_, b) in itertools.pairwise(user)]
    assert all(0.8 < g < 1.5 for g in gaps), f"intervalos {gaps}: as linhas foram escritas com 1 s entre elas"
