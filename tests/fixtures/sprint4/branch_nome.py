"""S4-08 — o `branch` devolve o nome do bloco que segue; o outro ramo (e o que vem depois) é pulado."""

from pipeorc import branch, extract, load, notify, pipeline


@extract
def ler():
    return 5


@branch
def decidir(n):
    return "grande" if n > 3 else "pequeno"


@load
def grande(n):
    return f"grande: {n}"


@load
def pequeno():
    return "pequeno"


@notify
def depois_pequeno(x):
    print("depois de", x)


@pipeline
def branch_nome():
    """Valores acima de 3 seguem pelo ramo grande."""
    n = ler()
    escolha = decidir(n)
    grande(escolha)
    p = pequeno(wait_for=escolha)
    depois_pequeno(p)
