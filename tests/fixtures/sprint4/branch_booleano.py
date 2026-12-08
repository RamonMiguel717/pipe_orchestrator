"""S4-08 — o `branch` devolve True/False e as opções da tag dizem os blocos de cada caso."""

from pipeorc import branch, extract, load, pipeline


@extract
def ler(limite=3):
    return limite


@branch(on_true="aprovar", on_false=["recusar"])
def conferir(valor):
    return valor >= 3


@load
def aprovar():
    return "aprovado"


@load
def recusar():
    return "recusado"


@pipeline
def branch_booleano(limite=3):
    """Com limite 3 ou mais, aprova; abaixo, recusa."""
    valor = ler(limite=limite)
    ok = conferir(valor)
    aprovar(wait_for=ok)
    recusar(wait_for=ok)
