"""S4-05 — contratos como Protocol e teste de conformidade reutilizável."""

from __future__ import annotations

import pytest

from pipeorc.plugins import ActionType, AlertChannel, Connector, Executor
from pipeorc.plugins.testing import check_action_type, check_alert_channel, check_connector, check_executor
from tests.unit.plugins.fakes import GoodChannel, GoodConnector, GoodExecutor, GoodType


def test_good_objects_follow_the_protocols():
    assert isinstance(GoodType(), ActionType)
    assert isinstance(GoodChannel(), AlertChannel)
    assert isinstance(GoodConnector(), Connector)
    assert isinstance(GoodExecutor(), Executor)
    check_action_type(GoodType())
    check_alert_channel(GoodChannel())
    check_connector(GoodConnector())
    check_executor(GoodExecutor())


def test_action_type_problems_are_listed_in_portuguese():
    class Bad(GoodType):
        name = "sql"  # sem prefixo
        color = "azul"
        label = ""
        requires_pipeorc = "qualquer"
        on_result = 3

    with pytest.raises(AssertionError) as e:
        check_action_type(Bad())
    msg = str(e.value)
    assert msg.startswith("tipo de ação 'sql' fora do contrato:")
    for part in (
        "prefixo",
        "'color'",
        "'label'",
        "'requires_pipeorc' inválido",
        "'on_result' precisa ser uma função",
    ):
        assert part in msg, part


def test_executor_methods_must_be_async():
    class Sync(GoodExecutor):
        def run(self, ctx, on_log):  # type: ignore[override]
            return None

    with pytest.raises(AssertionError, match="'run' precisa ser 'async def'"):
        check_executor(Sync())


def test_channel_and_connector_need_schema_and_method():
    class NoSend:
        name = "teste.canal"
        config_schema = "x"
        requires_pipeorc = ">=0.4"

    with pytest.raises(AssertionError) as e:
        check_alert_channel(NoSend())
    assert "config_schema" in str(e.value) and "falta o método 'send'" in str(e.value)

    class NoOpen:
        name = "teste.banco"
        config_schema: dict = {}

    with pytest.raises(AssertionError) as e:
        check_connector(NoOpen())
    assert "falta 'requires_pipeorc'" in str(e.value) and "'open'" in str(e.value)
