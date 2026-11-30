"""Cofre, resolução de ${secret:} e mascaramento (S2-11 a S2-13)."""

from __future__ import annotations

import stat
import sys

import pytest

from pipeorc import TagError, pipeline, secret, step
from pipeorc.ir import Task
from pipeorc.sdk.build import build
from pipeorc.server.engine.params import SECRET_ENV_PREFIX, ParamError, mask, resolve, secret_refs
from pipeorc.server.secrets import Vault, VaultError


def _task(**kw) -> Task:
    base = {
        "id": "t",
        "type": "step",
        "code": {"kind": "inline", "source": "def t(): pass", "entrypoint": "t"},
    }
    base.update(kw)
    return Task.model_validate(base)


def test_vault_roundtrip_and_key_file(tmp_path):
    vault = Vault(tmp_path / "secret.key")
    token = vault.encrypt("senha-super-secreta")
    assert "senha-super-secreta" not in token
    assert (tmp_path / "secret.key").exists()
    assert Vault(tmp_path / "secret.key").decrypt(token) == "senha-super-secreta"  # mesma chave em disco
    other = Vault(tmp_path / "outra.key")
    with pytest.raises(VaultError, match="chave do cofre"):
        other.decrypt(token)
    (tmp_path / "ruim.key").write_text("nao-e-chave")
    with pytest.raises(VaultError, match="inválida"):
        Vault(tmp_path / "ruim.key").encrypt("x")


@pytest.mark.skipif(sys.platform == "win32", reason="no Windows vale a ACL herdada da pasta do usuário")
def test_key_file_is_owner_only_on_posix(tmp_path):
    Vault(tmp_path / "secret.key").encrypt("x")
    assert stat.S_IMODE((tmp_path / "secret.key").stat().st_mode) == 0o600


def test_secret_refs_in_params_and_env():
    t1 = _task(
        params={"url": "${secret:DB_URL}", "n": 1, "p": "${param:dia}"},
        executor={
            "kind": "docker",
            "image": "python:3.12-slim",
            "env": {"CONN": "u:${secret:PW}@h", "X": "y"},
        },
    )
    assert secret_refs(t1) == {"DB_URL", "PW"}
    assert secret_refs(_task()) == set()


def test_resolve_keeps_values_out_of_params():
    t1 = _task(
        params={"url": "${secret:DB_URL}", "dia": "${param:dia}", "fixo": 3},
        executor={"kind": "docker", "image": "img", "env": {"CONN": "postgres://u:${secret:PW}@h/db"}},
    )
    out = resolve(t1, {"dia": "hoje"}, {"dia": "ontem"}, {"DB_URL": "postgres://segredo", "PW": "s3nh@"})
    assert out.params == {"url": {"$secret": "DB_URL"}, "dia": "ontem", "fixo": 3}
    assert out.env[SECRET_ENV_PREFIX + "DB_URL"] == "postgres://segredo"
    assert out.env["CONN"] == "postgres://u:s3nh@@h/db"
    assert out.secret_values == {"postgres://segredo", "s3nh@"}
    with pytest.raises(ParamError, match="'DB_URL' não existe"):
        resolve(t1, {"dia": "x"}, {}, {"PW": "x"})
    with pytest.raises(ParamError, match="não define"):
        resolve(_task(params={"p": "${param:nada}"}), {}, {}, {})


def test_mask():
    values = {"postgres://segredo", "abc", "segredo-longo"}
    assert mask("conectando em postgres://segredo agora", values) == "conectando em *** agora"
    assert mask("abc continua", values) == "abc continua"  # curto demais para mascarar
    assert mask("segredo-longo e postgres://segredo", values) == "*** e ***"


def test_sdk_secret_helper_build_and_dev_mode(monkeypatch):
    @step
    def usa(url):
        return url

    @pipeline
    def p():
        usa(secret("DB_URL"))

    ir = build(p)
    assert ir.tasks[0].params == {"url": "${secret:DB_URL}"}

    @pipeline
    def p2():
        return usa(url=secret("DB_URL"))

    monkeypatch.delenv("DB_URL", raising=False)
    monkeypatch.delenv("PIPEORC_SECRET_DB_URL", raising=False)
    with pytest.raises(TagError, match="variável de ambiente"):
        p2()
    monkeypatch.setenv("DB_URL", "do-ambiente")
    assert p2() == "do-ambiente"
    monkeypatch.setenv("PIPEORC_SECRET_DB_URL", "prefixado")
    assert p2() == "prefixado"
    with pytest.raises(TagError, match="nome inválido"):
        secret("com espaço")
