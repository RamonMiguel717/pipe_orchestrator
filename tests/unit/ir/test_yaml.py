"""S0-09 — YAML ida e volta sem perda."""

from __future__ import annotations

from pipeorc.ir import canonical_json, from_yaml, to_yaml
from pipeorc.sdk.build import build
from tests.helpers.builder import build_etl_vendas_by_blocks


def test_yaml_roundtrip_blocks():
    ir = build_etl_vendas_by_blocks()
    text = to_yaml(ir)
    back = from_yaml(text)
    assert canonical_json(back) == canonical_json(ir)
    assert "etl_vendas" in text and "extrair_vendas" in text


def test_yaml_roundtrip_tags(exemplo_etl):
    import importlib.util

    spec = importlib.util.spec_from_file_location("etl_vendas_yaml", exemplo_etl)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    ir = build(mod.etl_vendas, module_name="etl_vendas", module_path=str(exemplo_etl))
    assert canonical_json(from_yaml(to_yaml(ir))) == canonical_json(ir)


def test_yaml_preserves_unicode():
    ir = build_etl_vendas_by_blocks()
    assert "Extrai vendas e clientes" in to_yaml(ir)
    assert "\\u" not in to_yaml(ir)
