#!/usr/bin/env bash
# Verificação completa (DoD D2/D3): lint, tipos, interface (tipos, testes, build), testes Python com cobertura e pisos.
# Uso: scripts/check.sh [--skip-web]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [ -x ".venv/bin/python" ]; then PY=".venv/bin/python"; elif [ -x ".venv/Scripts/python.exe" ]; then PY=".venv/Scripts/python.exe"; else
  echo "Ambiente .venv não encontrado. Crie com: python3.14 -m venv .venv && .venv/bin/python -m pip install -e .[dev]"; exit 1; fi

step() { echo; echo "== $1 =="; }

step "ruff (formatação)"; "$PY" -m ruff format --check pipeorc tests exemplos scripts
step "ruff (lint)"; "$PY" -m ruff check pipeorc tests exemplos scripts
step "mypy (tipos)"; "$PY" -m mypy

if [ "${1:-}" != "--skip-web" ]; then
  if [ -f web/package.json ]; then
    pushd web >/dev/null
    [ -d node_modules ] || { step "npm ci"; npm ci --no-audit --no-fund; }
    step "prettier (formatação da interface, D-26)"; npm run --silent format:check
    step "tsc (tipos da interface)"; npm run --silent typecheck
    step "vitest (testes da interface)"; npm run --silent test
    step "build da interface"; npm run --silent build
    popd >/dev/null
  else
    echo; echo "(interface web ainda não existe; etapa pulada)"
  fi
fi

# testes e2e usam a interface compilada acima; sem ela, pulam com motivo
step "pytest (testes + cobertura)"; "$PY" -m pytest -q -rs --cov --cov-report=term-missing:skip-covered --cov-report=xml
step "pisos de cobertura (DoD D3)"; "$PY" scripts/coverage_floors.py coverage.xml
echo; echo "TUDO VERDE"
