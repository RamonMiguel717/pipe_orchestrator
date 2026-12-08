"""Faixa de versões do núcleo que um plugin aceita (`requires_pipeorc`, S4-07). SÓ BIBLIOTECA PADRÃO.

Subconjunto do PEP 440 suficiente para o V1: cláusulas separadas por vírgula com `>=`, `>`, `<=`, `<`,
`==` (aceita `.*` no fim), `!=` e `~=`. Sufixos de pré-lançamento (`0.5.0rc1`, `0.5.0.dev0`) contam como a
versão final.
"""

from __future__ import annotations

import re

_CLAUSE_RE = re.compile(r"^\s*(~=|==|!=|>=|<=|>|<)\s*([0-9]+(?:\.[0-9]+)*(?:\.\*)?)\s*$")


class SpecifierError(ValueError):
    pass


def release(version: str) -> tuple[int, ...]:
    """'0.5.0rc1' → (0, 5, 0)."""
    m = re.match(r"^\s*v?([0-9]+(?:\.[0-9]+)*)", version)
    if not m:
        raise SpecifierError(f"versão inválida: {version!r}")
    return tuple(int(p) for p in m.group(1).split("."))


def _pad(a: tuple[int, ...], n: int) -> tuple[int, ...]:
    return a + (0,) * (n - len(a))


def parse_specifier(spec: str) -> list[tuple[str, str]]:
    clauses = [c for c in spec.split(",") if c.strip()]
    if not clauses:
        raise SpecifierError(f"'requires_pipeorc' inválido: {spec!r} (ex.: '>=0.5,<1')")
    out: list[tuple[str, str]] = []
    for clause in clauses:
        m = _CLAUSE_RE.match(clause)
        if not m:
            raise SpecifierError(f"'requires_pipeorc' inválido: {spec!r} (ex.: '>=0.5,<1')")
        op, ver = m.groups()
        if ver.endswith(".*") and op not in ("==", "!="):
            raise SpecifierError(f"'requires_pipeorc' inválido: {spec!r} ('.*' só com == ou !=)")
        out.append((op, ver))
    return out


def _clause_ok(op: str, ver: str, current: tuple[int, ...]) -> bool:
    if ver.endswith(".*"):
        prefix = release(ver[:-2])
        same = current[: len(prefix)] == prefix
        return same if op == "==" else not same
    target = release(ver)
    n = max(len(target), len(current))
    a, b = _pad(current, n), _pad(target, n)
    if op == ">=":
        return a >= b
    if op == ">":
        return a > b
    if op == "<=":
        return a <= b
    if op == "<":
        return a < b
    if op == "==":
        return a == b
    if op == "!=":
        return a != b
    # ~=X.Y.Z: >= X.Y.Z e == X.Y.*
    if len(target) < 2:
        raise SpecifierError("'~=' precisa de pelo menos dois números (ex.: ~=0.5)")
    return a >= b and current[: len(target) - 1] == target[:-1]


def matches(spec: str, version: str) -> bool:
    current = release(version)
    return all(_clause_ok(op, ver, current) for op, ver in parse_specifier(spec))
