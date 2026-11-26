"""Pipeline de referência da Sprint 0 (mesma do spike A2 v0.3).

Registrar:  pipeorc register exemplos/etl_vendas.py
Executar:   pipeorc run etl_vendas --watch
Dev local:  python exemplos/etl_vendas.py
"""

from pipeorc import extract, load, notify, pipeline, step, test


@extract(retries=2)
def extrair_vendas():
    print("buscando vendas...")
    return [{"id": 1, "valor": 100.0}, {"id": 2, "valor": 250.5}]


@extract
def extrair_clientes():
    print("buscando clientes...")
    return {"1": "Ana", "2": "Bruno"}


@test
def validar(vendas):
    assert all(v["valor"] >= 0 for v in vendas), "valor negativo"
    print(f"{len(vendas)} vendas válidas")


@step
def transformar(vendas, clientes):
    return {"total": sum(v["valor"] for v in vendas), "clientes": len(clientes)}


@load(timeout=300)
def carregar(resumo, tabela="vendas_resumo"):
    print(f"gravando {resumo} em {tabela}")
    return {"tabela": tabela, "linhas": 1}


@notify
def notificar(canal="email"):
    print(f"aviso por {canal}: pipeline concluída")


@pipeline(schedule="0 6 * * *")
def etl_vendas(tabela="vendas_resumo_diario"):
    """Extrai vendas e clientes, valida, transforma e carrega o resumo."""
    vendas = extrair_vendas()  # sem ligação entre si: rodam em paralelo
    clientes = extrair_clientes()
    validar(vendas)  # @test: tudo abaixo espera por ela
    resumo = transformar(vendas, clientes)
    gravado = carregar(resumo, tabela=tabela)
    notificar(wait_for=gravado)  # ordem sem dados, dita explicitamente


if __name__ == "__main__":
    etl_vendas()
