"""S3-11 — código inline com erro: linha apontada no registro; limite de tamanho por bloco."""

from __future__ import annotations

from pipeorc.ir.inline import MAX_INLINE_BYTES
from tests.integration.conftest import inline_pipeline


def _details(client, ir) -> list[dict]:
    r = client.post("/pipelines:register", json=ir)
    assert r.status_code == 422, r.text
    error = r.json()["error"]
    assert error["code"] == "ir_invalid"
    return error["details"]


def test_syntax_error_points_to_the_line(client):
    source = "def quebra():\n    x = 1\n    return (x +\n"
    details = _details(client, inline_pipeline("com_erro", [("quebra", "step", source, {})]))
    assert details[0]["task"] == "quebra" and details[0]["line"] == 3
    assert details[0]["message"].startswith("bloco 'quebra', linha 3: erro de sintaxe")
    assert details[0]["field"] == "tasks.quebra.code.source"
    assert client.get("/pipelines/com_erro").status_code == 404


def test_block_size_limit(client):
    big = "def grande():\n    return 1\n" + "# " + "x" * MAX_INLINE_BYTES + "\n"
    details = _details(client, inline_pipeline("grande", [("grande", "step", big, {})]))
    assert "o limite é 64 KB por bloco" in details[0]["message"]


def test_function_must_exist_and_take_named_inputs(client):
    missing = _details(
        client, inline_pipeline("sem_funcao", [("passo", "step", "def outro():\n    return 1\n", {})])
    )
    assert "precisa definir a função passo(...)" in missing[0]["message"]
    star = _details(
        client, inline_pipeline("estrela", [("passo", "step", "def passo(*a, **k):\n    return 1\n", {})])
    )
    assert "*args e **kwargs não são aceitos" in star[0]["message"]
    extra = _details(
        client,
        inline_pipeline(
            "porta_inexistente",
            [
                ("a", "extract", "def a():\n    return 1\n", {}),
                ("b", "step", "def b():\n    return 1\n", {"inputs": {"x": "a"}}),
            ],
        ),
    )
    assert "'x' não é parâmetro da função do bloco" in extra[0]["message"]


def test_valid_inline_still_runs(client):
    from tests.integration.conftest import register_ir, run_and_wait

    ir = inline_pipeline(
        "ok",
        [
            ("a", "extract", "def a():\n    return 2\n", {}),
            ("b", "transform", "def b(n, vezes=3):\n    return n * vezes\n", {"inputs": {"n": "a"}}),
        ],
    )
    register_ir(client, ir)
    assert run_and_wait(client, "ok")["state"] == "SUCCESS"
