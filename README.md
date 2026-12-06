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
| 4–6. Sprint 2 (agendamento, confiabilidade e segredos) | **Aprovada** (gate em 2026-11-30); versão 0.2.0 |
| 4–6. Sprint 1 (executor Docker) | **Aprovada** (gate em 2026-12-06); versão 0.3.0 |
| Sprints 3 a 5, Entrega final | Não iniciadas |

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

O `check` roda formatação, lint, tipos, testes e build da interface, todos os testes Python (incluindo os de navegador e, com o Docker ligado, os de contêiner) e os pisos de cobertura. Termina com "TUDO VERDE" quando está tudo certo.

Com o Docker ligado, os testes de contêiner somam alguns minutos ao `check`. Para pulá-los numa rodada rápida (eles aparecem como pulados, com o motivo):

```powershell
$env:PIPEORC_TEST_DOCKER = "off"; .\scripts\check.ps1
```

Lockfiles (gerados com `pip-tools`, com hashes): `requirements.lock` tem só o que o produto precisa para rodar; `requirements-dev.lock` inclui as ferramentas de desenvolvimento. Depois de mudar dependências no `pyproject.toml`, regenere os dois:

```powershell
.venv\Scripts\pip-compile --generate-hashes --strip-extras --allow-unsafe -o requirements.lock pyproject.toml
```

```powershell
.venv\Scripts\pip-compile --generate-hashes --strip-extras --allow-unsafe --extra dev -o requirements-dev.lock pyproject.toml
```

Os lockfiles são resolvidos no Windows; em Linux, gere-os de novo na própria máquina (o SDK do Docker usa `pywin32` só no Windows).

## Testes rápidos no Windows

Dê dois cliques em `pipeorc-menu.cmd`, na raiz do projeto. O menu liga o servidor quando precisa e oferece:

| Opção | O que faz |
|---|---|
| 1 | Abre a interface no navegador, já autenticada |
| 2 | Registra ou atualiza uma pipeline: arraste o `.py` para a janela e tecle Enter; Enter vazio repete o último arquivo |
| 3 | Roda uma pipeline e acompanha os logs; Enter vazio repete a última |
| 4 | Mostra os runs recentes |
| 5 | Diagnóstico (servidor, Docker, contêineres esquecidos) |
| 6 | Reinicia o servidor: use depois de mudar o código do pipeorc |
| 7 | Atualiza o pipeorc (dependências, pacote e interface) e reinicia o servidor |
| 8 | Para o servidor |

Arrastar um `.py` para cima do `pipeorc-menu.cmd` registra a pipeline e abre o menu. O menu usa a pasta de dados padrão (`%LOCALAPPDATA%\pipeorc`, ou a de `PIPEORC_HOME`) e guarda nela o último arquivo e a última pipeline.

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

O `pipeorc ui` abre a interface em `http://127.0.0.1:7421` já com o token, mas não liga o servidor: ligue-o antes com `server start --detach`. Abrindo o endereço direto no navegador, a interface pede o token, que fica no `config.toml` da pasta de dados.

Passos em contêiner: [exemplos/etl_docker.py](exemplos/etl_docker.py) roda um passo em `python:3.12-slim` e outro em `alpine` (precisa do Docker Desktop ligado e do segredo `DB_URL`; veja o cabeçalho do arquivo).

`pipeorc doctor` mostra o diagnóstico do ambiente, inclusive o Docker e contêineres esquecidos (`pipeorc doctor --clean` remove). `pipeorc --help` lista todos os comandos. A API fica em `http://127.0.0.1:7421/api/v1`, com documentação em `/api/docs`.

## Documentação

Toda a documentação de planejamento, arquitetura, critérios de aceite e acompanhamento fica em [docs/](docs/README.md). Nenhuma etapa avança sem o documento de saída aprovado pelo Product Owner.
