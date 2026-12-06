"""Pipeline de referência da Sprint 1: passos em contêiner Docker (DoR-4).

- `carregar` roda na imagem python:3.12-slim e recebe o segredo DB_URL (só por variável de ambiente).
- `arquivar` é um passo do tipo container: roda um comando em alpine, sem código Python.
Os outros passos rodam no executor Local.

Antes:      pipeorc secrets set DB_URL
Registrar:  pipeorc register exemplos/etl_docker.py
Executar:   pipeorc run etl_docker --watch
"""

from pipeorc import container, extract, load, pipeline, secret, step, test


@extract
def extrair_vendas():
    print("lendo as vendas do dia...")
    return [
        {"loja": "centro", "valor": 120.0},
        {"loja": "norte", "valor": 80.5},
        {"loja": "sul", "valor": 150.0},
    ]


@test
def validar(vendas):
    assert all(v["valor"] >= 0 for v in vendas), "venda com valor negativo"
    print(f"{len(vendas)} vendas válidas")


@step
def resumir(vendas):
    return {"total": sum(v["valor"] for v in vendas), "lojas": len(vendas)}


@load(docker="python:3.12-slim", timeout=120)
def carregar(resumo, db_url):
    import platform
    import time

    print(f"rodando no contêiner: Python {platform.python_version()} ({platform.system()})")
    print(f"conectando em {db_url}")  # o valor do segredo aparece como *** no log
    for lote in range(1, 4):
        print(f"gravando lote {lote}/3")
        time.sleep(1)
    return {"gravado": resumo["total"], "lojas": resumo["lojas"]}


@container(image="alpine:3.20", command="echo 'arquivando o resumo'; cat /work/inputs.json; echo; date -u")
def arquivar(gravado): ...


@pipeline
def etl_docker():
    """Extrai, valida e resume no Local; carrega em python:3.12-slim; arquiva em alpine."""
    vendas = extrair_vendas()
    validar(vendas)
    resumo = resumir(vendas)
    gravado = carregar(resumo, db_url=secret("DB_URL"))
    arquivar(gravado)
