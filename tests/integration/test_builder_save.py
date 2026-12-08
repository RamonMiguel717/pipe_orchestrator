"""S3-08 — salvar no construtor usa o mesmo registro; versões e a diferença entre duas delas.
S3-10 — o código das funções de uma pipeline vinda de tags, para mostrar em modo leitura."""

from __future__ import annotations

import copy

from pipeorc.sdk.discovery import discover
from tests.integration.conftest import inline_pipeline, register_ir

BLOCKS = [
    ("ler", "extract", "def ler():\n    return [1, 2, 3]\n", {}),
    ("somar", "transform", "def somar(dados):\n    return sum(dados)\n", {"inputs": {"dados": "ler"}}),
]


def test_builder_ir_goes_through_the_same_register(client):
    ir = inline_pipeline("do_construtor", BLOCKS)
    assert ir["pipeline"]["source"] == {"kind": "builder", "module": None, "path": None}
    assert {tk["code"]["kind"] for tk in ir["tasks"]} == {"inline"}
    first = register_ir(client, ir)
    assert first["created"] is True and first["version"]["number"] == 1
    assert first["pipeline"]["source_kind"] == "builder" and first["pipeline"]["source_path"] is None

    # mesmo conteúdo: nenhuma versão nova
    again = client.post("/pipelines:register", json=ir).json()
    assert again["created"] is False and again["version"]["number"] == 1

    # conteúdo diferente: versão 2, com a diferença
    changed = copy.deepcopy(ir)
    changed["tasks"][1]["code"]["source"] = "def somar(dados):\n    return sum(dados) * 2\n"
    second = client.post("/pipelines:register", json=changed).json()
    assert second["created"] is True and second["version"]["number"] == 2
    assert second["diff"] == {"added": [], "removed": [], "changed": ["somar"]}


def test_diff_between_any_two_versions(client):
    ir = inline_pipeline("com_versoes", BLOCKS)
    register_ir(client, ir)
    v2 = copy.deepcopy(ir)
    v2["tasks"].append(
        {
            "id": "gravar",
            "type": "load",
            "inputs": {"total": "somar"},
            "after": [],
            "retries": 1,
            "timeout_s": None,
            "params": {},
            "executor": {"kind": "local"},
            "code": {
                "kind": "inline",
                "language": "python",
                "source": "def gravar(total):\n    return total\n",
                "entrypoint": "gravar",
            },
        }
    )
    register_ir(client, v2)
    v3 = copy.deepcopy(v2)
    v3["tasks"] = [tk for tk in v3["tasks"] if tk["id"] != "ler"]
    v3["tasks"][0]["inputs"] = {}
    v3["tasks"][0]["code"]["source"] = "def somar(dados=(1, 2)):\n    return sum(dados)\n"
    register_ir(client, v3)

    r = client.get("/pipelines/com_versoes/diff", params={"from": 1, "to": 3})
    assert r.status_code == 200, r.text
    assert r.json() == {
        "from_version": 1,
        "to_version": 3,
        "diff": {"added": ["gravar"], "removed": ["ler"], "changed": ["somar"]},
    }
    # ao contrário: o que entrou vira o que saiu
    back = client.get("/pipelines/com_versoes/diff", params={"from": 3, "to": 1}).json()["diff"]
    assert back == {"added": ["ler"], "removed": ["gravar"], "changed": ["somar"]}
    same = client.get("/pipelines/com_versoes/diff", params={"from": 2, "to": 2}).json()["diff"]
    assert same == {"added": [], "removed": [], "changed": []}

    missing = client.get("/pipelines/com_versoes/diff", params={"from": 1, "to": 9})
    assert missing.status_code == 404
    assert missing.json()["error"]["message"] == "Versão 9 da pipeline 'com_versoes' não encontrada."


def test_code_of_each_task_for_read_only_view(client, exemplo_etl):
    register_ir(client, discover(exemplo_etl)["pipelines"][0])
    r = client.get("/pipelines/etl_vendas/versions/1/code")
    assert r.status_code == 200, r.text
    tasks = {tk["task_id"]: tk for tk in r.json()["tasks"]}
    carregar = tasks["carregar"]
    assert carregar["error"] is None and carregar["path"].endswith("etl_vendas.py")
    # o recorte começa no decorador e termina no fim da função
    assert carregar["source"].startswith("@load(")
    assert "def carregar(" in carregar["source"]
    assert "def notificar(" not in carregar["source"]
    text = exemplo_etl.read_text(encoding="utf-8").splitlines()
    assert text[carregar["line"] - 1].startswith("@load(")

    # bloco do construtor: o próprio código inline
    register_ir(client, inline_pipeline("inline_code", BLOCKS))
    inline = client.get("/pipelines/inline_code/versions/1/code").json()["tasks"]
    assert inline[0] == {
        "task_id": "ler",
        "source": "def ler():\n    return [1, 2, 3]\n",
        "path": None,
        "line": 1,
        "error": None,
    }


def test_code_view_explains_a_moved_file(client, exemplo_etl, tmp_path):
    copy_path = tmp_path / "etl_vendas.py"
    copy_path.write_text(exemplo_etl.read_text(encoding="utf-8"), encoding="utf-8")
    register_ir(client, discover(copy_path)["pipelines"][0])
    copy_path.unlink()
    tasks = client.get("/pipelines/etl_vendas/versions/1/code").json()["tasks"]
    assert all(tk["source"] is None for tk in tasks)
    assert "não existe mais" in tasks[0]["error"]
