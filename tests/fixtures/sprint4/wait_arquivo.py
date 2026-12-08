"""S4-09 — o `wait` verifica de tempos em tempos até o arquivo aparecer (ou estourar a espera máxima)."""

from pipeorc import load, pipeline, wait


@wait(interval=1, max_wait=30)
def arquivo_pronto(caminho):
    import os

    return os.path.exists(caminho)


@load
def processar(caminho):
    with open(caminho, encoding="utf-8") as f:
        return f.read().strip()


@pipeline
def wait_arquivo(caminho="C:/dados/pronto.txt"):
    """Espera o arquivo de entrada e então o processa."""
    pronto = arquivo_pronto(caminho=caminho)
    processar(caminho=caminho, wait_for=pronto)
