"""S4-08 — junção depois de um `branch`: roda com o resultado do ramo escolhido e None do pulado."""

from pipeorc import branch, extract, load, pipeline, transform


@extract
def ler():
    return [1, 2, 3]


@branch
def escolher(linhas):
    return "somar" if len(linhas) > 2 else "contar"


@transform
def somar(linhas):
    return sum(linhas)


@transform
def contar(linhas):
    return len(linhas)


@load
def juntar(soma, contagem):
    return {"soma": soma, "contagem": contagem}


@pipeline
def branch_juncao():
    """Só um dos ramos roda; a junção recebe None no lugar do outro."""
    linhas = ler()
    escolha = escolher(linhas)
    soma = somar(linhas, wait_for=escolha)
    contagem = contar(linhas, wait_for=escolha)
    juntar(soma, contagem)
