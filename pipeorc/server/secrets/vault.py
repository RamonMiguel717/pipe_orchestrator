"""Cifra e decifra valores de segredos. A chave é criada no primeiro uso, com permissão restrita."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

SECRET_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,119}$")


class VaultError(Exception):
    pass


def _restrict(path: Path) -> None:
    if sys.platform != "win32":
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass


class Vault:
    def __init__(self, key_path: Path):
        self.key_path = key_path
        self._fernet: Fernet | None = None

    def _get(self) -> Fernet:
        if self._fernet is None:
            if self.key_path.exists():
                key = self.key_path.read_bytes().strip()
            else:
                self.key_path.parent.mkdir(parents=True, exist_ok=True)
                key = Fernet.generate_key()
                self.key_path.write_bytes(key)
                _restrict(self.key_path)
            try:
                self._fernet = Fernet(key)
            except ValueError as e:
                raise VaultError(f"chave do cofre inválida em {self.key_path}: {e}") from None
        return self._fernet

    def encrypt(self, value: str) -> str:
        return self._get().encrypt(value.encode("utf-8")).decode("ascii")

    def decrypt(self, token: str) -> str:
        try:
            return self._get().decrypt(token.encode("ascii")).decode("utf-8")
        except InvalidToken:
            raise VaultError(
                "não foi possível decifrar o segredo: a chave do cofre não é a mesma usada para cifrá-lo"
            ) from None
