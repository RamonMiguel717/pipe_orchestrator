"""S0-16 — `python -m pipeorc.sdk.discovery`: contrato de saída e códigos, exercitados em processo."""

from __future__ import annotations

import json

from pipeorc.sdk import discovery


def test_main_ok_prints_json(exemplo_etl, capsys):
    assert discovery.main([str(exemplo_etl)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["pipelines"][0]["pipeline"]["name"] == "etl_vendas" and data["warnings"] == []


def test_main_usage(capsys):
    assert discovery.main([]) == 2
    assert "uso:" in capsys.readouterr().err


def test_main_tag_error_code_3(tmp_path, capsys):
    mod = tmp_path / "mod_tag_error.py"
    mod.write_text("from pipeorc import step\n@step(retry=1)\ndef a(): ...\n", encoding="utf-8")
    assert discovery.main([str(mod)]) == 3
    assert "retries" in capsys.readouterr().err


def test_main_import_error_code_4(tmp_path, capsys):
    mod = tmp_path / "mod_import_error.py"
    mod.write_text("raise RuntimeError('quebrou no import')\n", encoding="utf-8")
    assert discovery.main([str(mod)]) == 4
    assert "quebrou no import" in capsys.readouterr().err


def test_untagged_warning_ignores_unreadable_file(tmp_path):
    missing = tmp_path / "sumiu.py"
    assert discovery._untagged_call_warnings(object(), missing) == []
