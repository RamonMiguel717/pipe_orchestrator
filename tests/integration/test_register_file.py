"""Registro pela interface: POST /pipelines:register-file recebe o caminho de um .py (ou de uma pasta)."""

from __future__ import annotations

import pathlib

PIPELINE = (
    "from pipeorc import pipeline, step\n"
    "@step\ndef a(rotulo):\n    return rotulo\n"
    "@pipeline\ndef {name}():\n    '''Extração diária das reclamações.'''\n    a(rotulo='relatório')\n"
)


def _write(folder: pathlib.Path, name: str, body: str | None = None) -> pathlib.Path:
    path = folder / f"{name}.py"
    path.write_text(body if body is not None else PIPELINE.format(name=name), encoding="utf-8")
    return path


def _names(client) -> list[str]:
    return [p["name"] for p in client.get("/pipelines").json()]


def test_registers_the_example_and_reports_no_change_the_second_time(client, exemplo_etl):
    r = client.post("/pipelines:register-file", json={"path": str(exemplo_etl)})
    assert r.status_code == 201, r.text
    (file,) = r.json()["files"]
    assert file["path"] == str(exemplo_etl)
    (result,) = file["pipelines"]
    assert result["created"] is True
    assert result["pipeline"]["name"] == "etl_vendas" and result["version"]["number"] == 1
    assert result["schedule"]["cron"] == "0 6 * * *"

    again = client.post("/pipelines:register-file", json={"path": str(exemplo_etl)}).json()
    assert again["files"][0]["pipelines"][0]["created"] is False

    # a lista devolve de onde cada pipeline veio: é o que a interface usa em "Registrar de novo"
    (pipe,) = client.get("/pipelines").json()
    assert pipe["source_path"] == str(exemplo_etl)


def test_accepts_the_path_as_windows_copies_it_with_quotes(client, tmp_path):
    path = _write(tmp_path, "com_aspas")
    r = client.post("/pipelines:register-file", json={"path": f'  "{path}"  '})
    assert r.status_code == 201, r.text
    assert _names(client) == ["com_aspas"]


def test_keeps_accents_from_the_file(client, tmp_path):
    path = _write(tmp_path, "acentos")
    result = client.post("/pipelines:register-file", json={"path": str(path)}).json()
    assert result["files"][0]["pipelines"][0]["pipeline"]["description"] == "Extração diária das reclamações."


def test_folder_registers_every_file_and_skips_private_ones(client, tmp_path):
    _write(tmp_path, "primeira")
    _write(tmp_path, "segunda")
    _write(tmp_path, "_rascunho")
    r = client.post("/pipelines:register-file", json={"path": str(tmp_path)})
    assert r.status_code == 201, r.text
    assert [pathlib.Path(f["path"]).name for f in r.json()["files"]] == ["primeira.py", "segunda.py"]
    assert sorted(_names(client)) == ["primeira", "segunda"]


def test_folder_with_a_broken_file_registers_nothing(client, tmp_path):
    _write(tmp_path, "boa")
    _write(tmp_path, "quebrada", "import modulo_que_nao_existe\n")
    r = client.post("/pipelines:register-file", json={"path": str(tmp_path)})
    assert r.status_code == 422
    error = r.json()["error"]
    assert error["code"] == "discovery_import"
    assert "quebrada.py" in error["message"]
    assert "ModuleNotFoundError" in error["details"][0]["message"]
    assert _names(client) == []


def test_tag_error_comes_with_the_message_from_the_sdk(client, tmp_path):
    path = _write(
        tmp_path,
        "tags_ruins",
        "from pipeorc import pipeline, step\n"
        "@step\ndef a():\n    return 1\n"
        "@pipeline\ndef tags_ruins():\n    if a():\n        a()\n",
    )
    r = client.post("/pipelines:register-file", json={"path": str(path)})
    assert r.status_code == 422
    error = r.json()["error"]
    assert error["code"] == "discovery_tags"
    assert error["details"][0]["field"] == str(path) and error["details"][0]["message"]


def test_refuses_what_is_not_a_python_file_on_this_machine(client, tmp_path):
    def code(path: str) -> str:
        r = client.post("/pipelines:register-file", json={"path": path})
        assert r.status_code == 422, r.text
        return r.json()["error"]["code"]

    assert code("pasta/arquivo.py") == "path_not_absolute"
    assert code('""') == "path_not_absolute"
    assert code(str(tmp_path / "nao_existe.py")) == "file_not_found"
    notes = tmp_path / "notas.txt"
    notes.write_text("x", encoding="utf-8")
    assert code(str(notes)) == "not_python"
    empty = tmp_path / "vazia"
    empty.mkdir()
    assert code(str(empty)) == "no_pipelines"
    assert code(str(_write(tmp_path, "sem_pipeline", "x = 1\n"))) == "no_pipelines"
