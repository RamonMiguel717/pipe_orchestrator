"""Pipeline de referência (S3-12, DoR-11): três passos em linha, com parâmetro literal e opções."""

from pipeorc import extract, load, pipeline, transform


@extract(retries=1)
def ler_pedidos():
    return [{"id": 1, "valor": 10.0}, {"id": 2, "valor": 5.5}]


@transform
def somar(pedidos, taxa=0.1):
    return sum(p["valor"] for p in pedidos) * (1 + taxa)


@load(timeout=60)
def gravar(total):
    print(f"total: {total}")
    return total


@pipeline
def linear():
    """Lê os pedidos, soma com a taxa e grava o total."""
    pedidos = ler_pedidos()
    total = somar(pedidos, taxa=0.2)
    gravar(total)
