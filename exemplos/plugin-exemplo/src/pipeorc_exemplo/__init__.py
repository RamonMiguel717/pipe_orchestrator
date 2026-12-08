"""Plugin de exemplo: o tipo de ação `exemplo.sql`.

O passo devolve um texto SQL; o gancho `on_result` executa a consulta no arquivo SQLite indicado no
parâmetro `banco` do passo e entrega as linhas (lista de dicionários) ao próximo passo.
Só usa a biblioteca padrão, então roda em qualquer Python, inclusive dentro de um contêiner.
"""

from __future__ import annotations

import sqlite3
from typing import Any


class SqlType:
    """Segue o contrato `pipeorc.plugins.ActionType`."""

    name = "exemplo.sql"
    label = "Consulta SQL"
    description = "Devolve uma consulta SQL; o plugin executa no SQLite de 'banco' e entrega as linhas."
    icon = "database"
    color = "#0e7490"
    # {nome} vira o nome do bloco no construtor
    code_template = (
        "def {nome}(banco: str = 'C:/dados/vendas.db'):\n"
        '    """Devolve a consulta. O plugin exemplo.sql executa no SQLite indicado em banco."""\n'
        "    return 'SELECT 1 AS um'\n"
    )
    requires_pipeorc = ">=0.5,<1"

    def on_result(self, value: Any, ctx: dict[str, Any]) -> list[dict[str, Any]]:
        """Roda no runner, depois da função do passo. `ctx['params']` traz os argumentos do passo."""
        if not isinstance(value, str) or not value.strip():
            raise ValueError("o passo exemplo.sql precisa devolver o texto de uma consulta SQL")
        banco = ctx["params"].get("banco")
        if not banco:
            raise ValueError("o passo exemplo.sql precisa do parâmetro banco='caminho/do/arquivo.db'")
        with sqlite3.connect(banco) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(value).fetchall()
        return [dict(r) for r in rows]


sql = SqlType()
