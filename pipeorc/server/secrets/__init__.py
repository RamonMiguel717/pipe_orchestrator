"""Cofre de segredos (B12): valores cifrados com Fernet; chave em <dados>/secret.key."""

from pipeorc.server.secrets.vault import SECRET_NAME_RE, Vault, VaultError

__all__ = ["SECRET_NAME_RE", "Vault", "VaultError"]
