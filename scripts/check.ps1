# Verificação completa (DoD D2/D3): lint, tipos, interface (tipos, testes, build), testes Python com cobertura e pisos.
# Uso: .\scripts\check.ps1 [-SkipWeb]
param([switch]$SkipWeb)

# Windows PowerShell 5.1 transforma qualquer linha em stderr de um programa nativo em erro; com "Stop" isso
# abortaria o script por um simples aviso. O sucesso de cada etapa é decidido só pelo código de saída.
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
  Write-Host "Ambiente .venv não encontrado. Crie com: py -3.14 -m venv .venv; .venv\Scripts\python -m pip install -e .[dev]" -ForegroundColor Red
  exit 1
}

function Step($name, $block) {
  Write-Host "`n== $name ==" -ForegroundColor Cyan
  & $block
  if ($LASTEXITCODE -ne 0) { Write-Host "FALHOU: $name" -ForegroundColor Red; exit $LASTEXITCODE }
}

Step "ruff (formatação)" { & $py -m ruff format --check pipeorc tests exemplos scripts }
Step "ruff (lint)"       { & $py -m ruff check pipeorc tests exemplos scripts }
Step "mypy (tipos)"      { & $py -m mypy }

if (-not $SkipWeb) {
  if (Test-Path (Join-Path $root "web\package.json")) {
    Push-Location (Join-Path $root "web")
    try {
      if (-not (Test-Path "node_modules")) { Step "npm ci" { npm ci --no-audit --no-fund } }
      Step "tsc (tipos da interface)"     { npm run --silent typecheck }
      Step "vitest (testes da interface)" { npm run --silent test }
      Step "build da interface"           { npm run --silent build }
    } finally { Pop-Location }
  } else {
    Write-Host "`n(interface web ainda não existe; etapa pulada)" -ForegroundColor Yellow
  }
}

# testes e2e usam a interface compilada acima; sem ela, pulam com motivo
Step "pytest (testes + cobertura)" { & $py -m pytest -q -rs --cov --cov-report=term-missing:skip-covered --cov-report=xml }
Step "pisos de cobertura (DoD D3)" { & $py scripts\coverage_floors.py coverage.xml }

Write-Host "`nTUDO VERDE" -ForegroundColor Green
