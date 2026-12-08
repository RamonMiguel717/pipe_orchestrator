"""Pipeline de referência (S3-12, DoR-11): portão @test, wait_for, Docker e contêiner."""

from pipeorc import container, extract, load, notify, pipeline, step, test


@extract
def ler_arquivo():
    return [3, 1, 2]


@test
def conferir(linhas):
    assert linhas, "arquivo vazio"


@step(retries=2)
def ordenar(linhas):
    return sorted(linhas)


@load(executor={"kind": "docker", "image": "python:3.12-slim", "env": {"MODO": "teste"}})
def publicar(ordenadas):
    return len(ordenadas)


@container(image="alpine:3.20", command='echo "olá do contêiner"')
def arquivar():
    """Sem código Python: roda a imagem e o comando."""


@notify
def avisar(canal="email"):
    print(f"aviso por {canal}: pipeline concluída")


@pipeline
def portao_wait_for():
    """O teste é portão para o resto; o aviso espera a publicação e o arquivo."""
    linhas = ler_arquivo()
    conferir(linhas)  # portão: tudo abaixo espera por ele
    ordenadas = ordenar(linhas)
    feito = publicar(ordenadas)
    arquivo = arquivar(wait_for=feito)
    avisar(wait_for=[feito, arquivo])
