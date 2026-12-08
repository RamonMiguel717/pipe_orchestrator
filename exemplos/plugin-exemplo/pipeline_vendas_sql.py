"""Pipeline que usa o tipo de plugin exemplo.sql (instale o plugin antes: veja o README)."""

from pipeorc import load, pipeline
from pipeorc.tags import exemplo


@exemplo.sql
def vendas_por_loja(banco: str):
    return "SELECT loja, SUM(total) AS total FROM vendas GROUP BY loja ORDER BY loja"


@load
def mostrar(linhas):
    for linha in linhas:
        print(f"{linha['loja']}: {linha['total']:.2f}")
    return len(linhas)


@pipeline
def vendas_sql(banco: str = "C:/dados/vendas.db"):
    mostrar(vendas_por_loja(banco))
