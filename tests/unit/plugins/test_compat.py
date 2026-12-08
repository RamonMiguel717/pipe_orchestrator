"""S4-07 — o plugin declara a versão do núcleo que aceita; incompatível é recusado com mensagem."""

from __future__ import annotations

import pytest

from pipeorc.plugins.loader import load_plugins
from pipeorc.plugins.versions import SpecifierError, matches
from tests.unit.plugins.fakes import FakeEntryPoint, GoodType, fake_entry_points


@pytest.mark.parametrize(
    ("spec", "version", "ok"),
    [
        (">=0.5", "0.5.0", True),
        (">=0.5", "0.4.9", False),
        (">=0.5,<1", "1.0.0", False),
        (">=0.5,<1", "0.9.3", True),
        ("==0.5.*", "0.5.7", True),
        ("==0.5.*", "0.6.0", False),
        ("!=0.5.1", "0.5.1", False),
        ("~=0.5", "0.9", True),
        ("~=0.5", "1.0", False),
        ("~=0.5.2", "0.5.9", True),
        ("~=0.5.2", "0.6.0", False),
        (">0.5", "0.5.0rc1", False),
        ("<=0.5", "0.5", True),
    ],
)
def test_matches(spec, version, ok):
    assert matches(spec, version) is ok


@pytest.mark.parametrize("spec", ["", "0.5", ">=x", "~=1", ">=0.5.*"])
def test_bad_specifiers(spec):
    with pytest.raises(SpecifierError):
        matches(spec, "0.5.0")


def _load(obj, version="0.5.0"):
    eps = fake_entry_points({"action_types": [FakeEntryPoint("teste.sql", obj, "pacote-x", "2.1")]})
    return load_plugins(version, entry_points=eps)


def test_incompatible_version_is_refused_with_message():
    class Future(GoodType):
        requires_pipeorc = ">=0.6"

    reg = _load(Future())
    (info,) = reg.infos
    assert info.state == "recusado"
    assert info.message == "o plugin pacote-x pede pipeorc >=0.6; este é 0.5.0"
    assert reg.action_types == {}


def test_missing_and_invalid_declaration_are_refused():
    class Missing(GoodType):
        requires_pipeorc = ""

    assert "não declara 'requires_pipeorc'" in _load(Missing()).infos[0].message

    class Invalid(GoodType):
        requires_pipeorc = "qualquer uma"

    info = _load(Invalid()).infos[0]
    assert info.state == "recusado" and "inválido" in info.message


def test_compatible_is_loaded():
    reg = _load(GoodType(), "0.5.0")
    assert reg.infos[0].state == "ok" and "teste.sql" in reg.action_types
