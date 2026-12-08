# Pipe Orchestrator (nome provisório)

Orquestrador de pipelines **local-first**: instalado na máquina, com **API aberta** para conexão com servidor e **Docker** como executor de primeira classe.

Duas portas de entrada para definir uma pipeline, que convergem para a mesma definição interna:

1. **Código com tags** — o desenvolvedor anota o próprio código com tags; o sistema interpreta e monta a pipeline.
2. **Construtor de blocos** — dentro do app, o usuário cria blocos de ação (cada um com a tag do tipo de ação) e compartimenta o código em cada bloco.

**Para usar o sistema** (escrever, registrar, rodar e atualizar pipelines), comece pelo [Guia do usuário](docs/07-entrega-final/guia-do-usuario.md): explica como o pipeorc funciona e traz um tutorial completo.

## Estado atual

| Etapa | Situação |
|---|---|
| 1. Planejamento | **Aprovada** (Gate 1 em 2026-11-22) |
| 2. Arquitetura | **Aprovada** (Gate 2 em 2026-11-22): 12 ADRs, arquitetura, plano de 6 sprints |
| 3. Critérios de aceite | **Aprovada** (Gate 3 em 2026-11-23): DoR, DoD e 114 critérios |
| 4–6. Sprint 0 (esqueleto andante) | **Aprovada** (gate em 2026-11-25) |
| 4–6. Sprint 2 (agendamento, confiabilidade e segredos) | **Aprovada** (gate em 2026-11-30); versão 0.2.0 |
| 4–6. Sprint 1 (executor Docker) | **Aprovada** (gate em 2026-12-06); versão 0.3.0 |
| 4–6. Sprint 3 (construtor de blocos) | **Aprovada com ressalva** (gate em 2026-12-08; variante Docker do fluxo de ponta a ponta vai para a Sprint 4); versão 0.4.0 |
| Sprints 4 e 5, Entrega final | Não iniciadas |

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

Exemplo completo em [exemplos/etl_vendas.py](exemplos/etl_vendas.py). Passo a passo para criar e atualizar a sua no [Guia do usuário](docs/07-entrega-final/guia-do-usuario.md).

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

## Operação pela interface

As operações do menu também estão na interface, na página **Operação** (`http://127.0.0.1:7421/system`, item "Operação" do cabeçalho):

| No menu | Na página Operação |
|---|---|
| 2 | **Registrar ou atualizar:** cole o caminho completo do `.py` (ou de uma pasta) e clique em Registrar. Os arquivos já registrados ficam listados, com "Registrar de novo" |
| 3 | **Rodar e acompanhar:** escolha a pipeline e clique em "Executar e acompanhar"; abre a página do run, com estados e logs ao vivo |
| 4 | **Runs recentes:** os seis últimos, atualizados ao vivo |
| 5 | **Diagnóstico:** as verificações do `pipeorc doctor`, com botão para remover contêineres esquecidos |
| 6, 7 e 8 | **Servidor:** Reiniciar, "Atualizar o pipeorc e reiniciar" e Parar. A página espera o servidor voltar e mostra o registro da última operação |

O caminho é o da máquina onde o servidor roda: no Explorador de Arquivos, Shift + botão direito no arquivo, "Copiar como caminho", e cole (as aspas são ignoradas). O navegador não envia o arquivo; o servidor lê o `.py` no lugar, como o `pipeorc register`.

Duas coisas continuam fora da interface, porque ela depende do servidor ligado: **ligar um servidor parado** (opção 1 do menu, ou `pipeorc server start --detach`) e a opção 1 em si (abrir a interface). Reiniciar, atualizar e parar interrompem os runs em execução; a página avisa antes quando há algum. O botão de atualizar só aparece habilitado quando o pipeorc roda do código-fonte (instalação editável); o registro fica em `maintenance.log`, na pasta de dados.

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

## Acessar a interface

Com o servidor ligado (`server start --detach`):

```powershell
.venv\Scripts\pipeorc ui
```

Abre `http://127.0.0.1:7421` no navegador padrão **já autenticado**. O navegador guarda o acesso: nas próximas vezes basta abrir o endereço. É o caminho recomendado — não é preciso copiar token nenhum.

Se a tela **"Conectar ao pipeorc"** aparecer (outro navegador, janela anônima, endereço digitado à mão), rode `pipeorc ui` de novo ou cole o token. Este comando copia o token para a área de transferência, sem as aspas:

```powershell
$dados = if ($env:PIPEORC_HOME) { $env:PIPEORC_HOME } else { "$env:LOCALAPPDATA\pipeorc" }
(Select-String -Path "$dados\config.toml" -Pattern '^token = "(.+)"').Matches[0].Groups[1].Value | Set-Clipboard
```

**"O servidor recusou o token"** quer dizer que o valor colado não é o deste servidor. As causas, da mais comum para a menos:

| Causa | Como resolver |
|---|---|
| Token copiado do `config.toml` **com as aspas** | Cole só o valor (`po_...`), ou use o comando acima |
| Token de **outra pasta de dados** (outro `PIPEORC_HOME`, um servidor de teste, uma instalação antiga, um servidor ligado por um programa empacotado: veja "duas pastas de dados" abaixo) | Cada pasta de dados tem o seu token; use o do `config.toml` da pasta do servidor que está ligado |
| Token trocado por `pipeorc token reset` ou revogado | `pipeorc ui` usa sempre o atual |

Outras situações:

- **Página em branco ou "Not Found" em `/`:** a interface não foi compilada. Precisa do Node 20+; compile com a opção 7 do `pipeorc-menu.cmd` (ou "Atualizar o pipeorc e reiniciar", na página Operação de uma interface antiga), ou `npm ci` e `npm run build` na pasta `web`, e reinicie o servidor.
- **Nada responde no endereço:** o servidor está desligado. `pipeorc server status` confirma; `pipeorc ui` não liga o servidor.
- **O menu e o terminal mostram dados diferentes, ou o banco acusa `database disk image is malformed`:** há duas pastas de dados. Programas instalados como pacote do Windows (MSIX), e tudo o que eles iniciam, recebem uma cópia privada de `%LOCALAPPDATA%`; um servidor ligado por um deles usa outra `%LOCALAPPDATA%\pipeorc`, com outro token, e os arquivos do SQLite das duas pastas podem se misturar. Defina a variável de usuário `PIPEORC_HOME` com uma pasta fora de `AppData` (por exemplo `C:\Users\<você>\pipeorc-data`) e use só ela; `pipeorc doctor` mostra a pasta em uso.
- **`127.0.0.1` e `localhost` contam como sites diferentes** para o navegador: o acesso guardado em um não vale no outro.
- **Ir direto a um run:** `http://127.0.0.1:7421/runs/<id do run>` (o id aparece em `pipeorc runs`).

Passos em contêiner: [exemplos/etl_docker.py](exemplos/etl_docker.py) roda um passo em `python:3.12-slim` e outro em `alpine` (precisa do Docker Desktop ligado e do segredo `DB_URL`; veja o cabeçalho do arquivo).

`pipeorc doctor` mostra o diagnóstico do ambiente, inclusive o Docker e contêineres esquecidos (`pipeorc doctor --clean` remove). `pipeorc --help` lista todos os comandos. A API fica em `http://127.0.0.1:7421/api/v1`, com documentação em `/api/docs`.

## Documentação

Toda a documentação de planejamento, arquitetura, critérios de aceite e acompanhamento fica em [docs/](docs/README.md). Nenhuma etapa avança sem o documento de saída aprovado pelo Product Owner.
