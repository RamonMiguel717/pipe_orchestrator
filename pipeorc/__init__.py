"""pipeorc — orquestrador de pipelines local-first (identificador técnico provisório).

Este módulo raiz importa APENAS código de biblioteca padrão (ADR-0009): o pacote precisa ser
importável dentro de qualquer imagem Python, sem instalar nada, para o runner executar o código
do usuário que faz `from pipeorc import step`.
"""

from pipeorc.sdk.connect import connect
from pipeorc.sdk.errors import TagError
from pipeorc.sdk.secrets import secret
from pipeorc.sdk.tags import (
    branch,
    container,
    extract,
    load,
    notify,
    pipeline,
    step,
    test,
    transform,
    wait,
)

__version__ = "0.5.0"

__all__ = [
    "TagError",
    "__version__",
    "branch",
    "connect",
    "container",
    "extract",
    "load",
    "notify",
    "pipeline",
    "secret",
    "step",
    "test",
    "transform",
    "wait",
]
