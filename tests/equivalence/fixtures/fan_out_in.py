"""Pipeline de referência (S3-12, DoR-11): abre em três ramos paralelos e junta de novo."""

from pipeorc import extract, load, pipeline, step, transform


@extract
def origem():
    return list(range(10))


@transform
def pares(numeros):
    return [n for n in numeros if n % 2 == 0]


@transform
def impares(numeros):
    return [n for n in numeros if n % 2 == 1]


@transform
def quadrados(numeros):
    return [n * n for n in numeros]


@step
def juntar(pares, impares, quadrados):
    return {"pares": len(pares), "impares": len(impares), "soma_quadrados": sum(quadrados)}


@load
def salvar(resumo, destino="resumo.json"):
    print(f"salvando {resumo} em {destino}")
    return destino


@pipeline(schedule="30 7 * * 1-5")
def fan_out_in():
    """Um número vira três listas em paralelo, que são juntadas e salvas."""
    numeros = origem()
    p = pares(numeros)
    i = impares(numeros)
    q = quadrados(numeros)
    resumo = juntar(p, i, q)
    salvar(resumo)
