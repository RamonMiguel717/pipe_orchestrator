"""S4-11 — duas pipelines para encadear: `destino` roda quando `origem` terminar (gatilho pela API ou CLI:
`pipeorc triggers add destino --after origem`). O encadeamento não fica no código (DoR-13)."""

from pipeorc import extract, load, pipeline


@extract
def gerar():
    return 42


@load
def consumir():
    print("origem terminou; destino rodando")
    return "ok"


@pipeline
def origem():
    """Primeira da cadeia."""
    gerar()


@pipeline
def destino():
    """Roda depois de `origem`."""
    consumir()
