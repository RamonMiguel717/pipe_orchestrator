# Pipe Orchestrator (nome provisório)

Orquestrador de pipelines **local-first**: instalado na máquina, com **API aberta** para conexão com servidor e **Docker** como executor de primeira classe.

Duas portas de entrada para definir uma pipeline, que convergem para a mesma definição interna:

1. **Código com tags** — o desenvolvedor anota o próprio código com tags; o sistema interpreta e monta a pipeline.
2. **Construtor de blocos** — dentro do app, o usuário cria blocos de ação (cada um com a tag do tipo de ação) e compartimenta o código em cada bloco.

## Estado atual

| Etapa | Situação |
|---|---|
| 1. Planejamento | **Aprovada** (Gate 1 em 2026-11-22) |
| 2. Arquitetura | **Aprovada** (Gate 2 em 2026-11-22): 12 ADRs, arquitetura, plano de 6 sprints |
| 3. Critérios de aceite | **Aprovada** (Gate 3 em 2026-11-23): DoR, DoD e 114 critérios |
| 4–6. Sprint 0 (esqueleto andante) | **Aprovada** (gate em 2026-11-25) |
| Sprints 1 a 5, Entrega final | Não iniciadas; a Sprint 1 exige o Docker Desktop instalado |

Acompanhamento detalhado em [docs/00-processo/STATUS.md](docs/00-processo/STATUS.md).

## Como fica o código do usuário

```python
from pipeorc import extract, load, notify, pipeline, step, test

@extract(retries=2)
def extrair_vendas(): ...

@test
def validar(vendas): assert all(v["valor"] >= 0 for v in vendas)

@step
def transformar(vendas): ...

@load
def carregar(resumo): ...

@notify
def notificar(): ...

@pipeline(schedule="0 6 * * *")
def etl_vendas():
    vendas = extrair_vendas()
    validar(vendas)                 # @test: o que vem depois espera por ele
    resumo = transformar(vendas)    # só dados ordenam
    gravado = carregar(resumo)
    notificar(wait_for=gravado)     # ordem sem dados
```

Exemplo completo em [exemplos/etl_vendas.py](exemplos/etl_vendas.py).

## Desenvolvimento

Pré-requisitos: Python 3.12 ou superior (a máquina de referência usa 3.14) e Node 20 ou superior.

```powershell
py -3.14 -m venv .venv
```

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.lock
```

```powershell
.venv\Scripts\python -m pip install -e . --no-deps
```

```powershell
.venv\Scripts\python -m playwright install chromium
```

```powershell
.\scripts\check.ps1
```

O `check` roda formatação, lint, tipos, testes e build da interface, todos os testes Python (incluindo os de navegador) e os pisos de cobertura. Termina com "TUDO VERDE" quando está tudo certo.

## Uso local

```powershell
.venv\Scripts\pipeorc init
```

```powershell
.venv\Scripts\pipeorc server start --detach
```

```powershell
.venv\Scripts\pipeorc register exemplos\etl_vendas.py
```

```powershell
.venv\Scripts\pipeorc run etl_vendas --watch
```

```powershell
.venv\Scripts\pipeorc ui
```

`pipeorc doctor` mostra o diagnóstico do ambiente. `pipeorc --help` lista todos os comandos. A API fica em `http://127.0.0.1:7421/api/v1`, com documentação em `/api/docs`.

## Documentação

Toda a documentação de planejamento, arquitetura, critérios de aceite e acompanhamento fica em [docs/](docs/README.md). Nenhuma etapa avança sem o documento de saída aprovado pelo Product Owner.
