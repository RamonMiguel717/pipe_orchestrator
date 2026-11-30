"""`secret("NOME")`: referência a um segredo do cofre para usar como argumento de um passo.

Só biblioteca padrão. Exemplo:

    @load
    def carregar(resumo, url): ...

    @pipeline
    def etl():
        carregar(resumo, url=secret("DB_URL"))

O valor nunca passa pelo código da pipeline nem pela definição: na IR fica `${secret:DB_URL}` e o servidor
entrega o valor só à tarefa, na hora da execução (S2-12). Em modo de desenvolvimento (`python etl.py`),
o valor vem da variável de ambiente `DB_URL` ou `PIPEORC_SECRET_DB_URL`.
"""

from __future__ import annotations

import os
import re

from pipeorc.sdk.errors import TagError

_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,119}$")


class SecretRef(str):
    """Texto `${secret:NOME}` que o modo de desenvolvimento troca pelo valor da variável de ambiente."""

    name: str

    def __new__(cls, name: str) -> SecretRef:
        obj = super().__new__(cls, f"${{secret:{name}}}")
        obj.name = name
        return obj

    def dev_value(self) -> str:
        for var in (f"PIPEORC_SECRET_{self.name}", self.name):
            if var in os.environ:
                return os.environ[var]
        raise TagError(
            f"segredo '{self.name}': em modo de desenvolvimento, defina a variável de ambiente "
            f"{self.name} (ou PIPEORC_SECRET_{self.name})"
        )


def secret(name: str) -> SecretRef:
    if not isinstance(name, str) or not _NAME.match(name):
        raise TagError(
            f"secret({name!r}): nome inválido; use letras, números e '_', começando por letra ou '_'"
        )
    return SecretRef(name)


# função da própria biblioteca, feita para ser chamada no corpo da @pipeline: a descoberta não avisa
secret.__pipeorc_helper__ = True  # type: ignore[attr-defined]
