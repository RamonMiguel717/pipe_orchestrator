"""S4-04 — carga por entry points nos quatro grupos; plugin com erro é isolado, aparece em /info e no
doctor, e o servidor sobe."""

from __future__ import annotations

from pipeorc.plugins.loader import load_plugins
from tests.integration.conftest import inline_pipeline
from tests.unit.plugins.fakes import (
    FakeEntryPoint,
    GoodChannel,
    GoodConnector,
    GoodExecutor,
    GoodType,
    fake_entry_points,
)


class Renamed(GoodType):
    name = "teste.outro_nome"


class Broken(GoodType):
    color = "vermelho"


class Email(GoodChannel):
    name = "email"  # nome do núcleo: recusado


def _registry():
    return load_plugins(
        "0.5.0",
        entry_points=fake_entry_points(
            {
                "action_types": [
                    FakeEntryPoint("teste.sql", GoodType, "pacote-bom", "1.2"),  # classe: é instanciada
                    FakeEntryPoint("teste.quebrado", ImportError("No module named 'pandas'"), "pacote-ruim"),
                    FakeEntryPoint("teste.contrato", Broken(), "pacote-ruim"),
                    FakeEntryPoint("teste.renomeado", Renamed(), "pacote-ruim"),
                ],
                "executors": [FakeEntryPoint("teste.remoto", GoodExecutor())],
                "connectors": [FakeEntryPoint("teste.banco", GoodConnector())],
                "alerts": [FakeEntryPoint("teste.canal", GoodChannel()), FakeEntryPoint("email", Email())],
            }
        ),
    )


def test_registry_isolates_each_failure():
    reg = _registry()
    states = {(i.group, i.name): (i.state, i.message) for i in reg.infos}
    assert states[("action_types", "teste.sql")] == ("ok", "")
    assert states[("action_types", "teste.quebrado")] == (
        "erro",
        "falhou ao importar: ImportError: No module named 'pandas'",
    )
    assert states[("action_types", "teste.contrato")][0] == "erro"
    assert "'color'" in states[("action_types", "teste.contrato")][1]
    assert states[("action_types", "teste.renomeado")] == (
        "erro",
        "o entry point se chama 'teste.renomeado', mas o objeto se chama 'teste.outro_nome'",
    )
    assert states[("alerts", "email")] == ("recusado", "o nome 'email' é do núcleo do pipeorc")
    assert set(reg.action_types) == {"teste.sql"}
    assert set(reg.executors) == {"teste.remoto"}
    assert set(reg.connectors) == {"teste.banco"}
    assert set(reg.alerts) == {"teste.canal"}


def test_server_starts_and_lists_plugins_in_info_and_doctor(server_factory):
    handle = server_factory(plugins=_registry())
    with handle.client() as client:
        assert client.get("/health").status_code == 200
        info = client.get("/info").json()
        listed = {(p["group"], p["name"]): p for p in info["plugins"]}
        assert listed[("action_types", "teste.sql")]["state"] == "ok"
        assert listed[("action_types", "teste.sql")]["package"] == "pacote-bom"
        assert listed[("action_types", "teste.quebrado")]["state"] == "erro"
        assert "pandas" in listed[("action_types", "teste.quebrado")]["message"]
        remote = next(e for e in info["executors"] if e["kind"] == "teste.remoto")
        assert remote["status"] == "unknown" and remote["message"].startswith("NotImplementedError")
        types = {t["name"]: t for t in client.get("/action-types").json()}
        assert "step" in types and types["step"]["plugin"] is None
        assert types["teste.sql"]["label"] == "SQL de teste"
        assert types["teste.sql"]["code_template"].startswith("def {nome}")
        assert "teste.quebrado" not in types
        rows = {r["name"]: r for r in client.get("/system/doctor").json()["rows"]}
        assert rows["plugin:teste.sql"]["status"] == "ok"
        assert rows["plugin:teste.quebrado"]["status"] == "warn"
        assert "pandas" in rows["plugin:teste.quebrado"]["message"]


def test_register_refuses_types_and_executors_not_installed(server_factory):
    handle = server_factory(plugins=_registry())
    with handle.client() as client:
        ok = inline_pipeline("com_plugin", [("c", "teste.sql", "def c():\n    return 'SELECT 1'\n", {})])
        assert client.post("/pipelines:register", json=ok).status_code == 201
        bad = inline_pipeline("sem_plugin", [("c", "outro.sql", "def c():\n    return 1\n", {})])
        r = client.post("/pipelines:register", json=bad)
        assert r.status_code == 422
        assert r.json()["error"]["code"] == "type_not_installed"
        assert "o tipo 'outro.sql', que não está instalado" in r.json()["error"]["message"]
        bad_exec = inline_pipeline(
            "sem_executor",
            [("c", "step", "def c():\n    return 1\n", {"executor": {"kind": "outro.remoto", "config": {}}})],
        )
        r = client.post("/pipelines:validate", json=bad_exec)
        assert r.status_code == 422 and r.json()["error"]["code"] == "executor_not_installed"
