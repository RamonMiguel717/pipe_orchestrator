"""O teste de conformidade que todo plugin deveria ter (S4-05)."""

import sqlite3

from pipeorc_exemplo import sql

from pipeorc.plugins.testing import check_action_type


def test_segue_o_contrato():
    check_action_type(sql)


def test_on_result_executa_a_consulta(tmp_path):
    banco = tmp_path / "vendas.db"
    with sqlite3.connect(banco) as conn:
        conn.execute("CREATE TABLE vendas (loja TEXT, total REAL)")
        conn.executemany("INSERT INTO vendas VALUES (?, ?)", [("centro", 10.0), ("norte", 5.5)])
    linhas = sql.on_result("SELECT loja, total FROM vendas ORDER BY loja", {"params": {"banco": str(banco)}})
    assert linhas == [{"loja": "centro", "total": 10.0}, {"loja": "norte", "total": 5.5}]
