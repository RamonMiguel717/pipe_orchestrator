# Guia do usuário — Pipe Orchestrator (pipeorc)

| Campo | Valor |
|---|---|
| Status | `Em validação` — entregue para leitura do Product Owner |
| Versão | 0.4 |
| Data | 2026-12-08 |
| Vale para | pipeorc 0.5.0, no Windows (confira com `pipeorc --version`) |

Este guia é para quem vai **usar** o pipeorc: escrever uma pipeline, colocá-la no sistema, rodar, acompanhar e atualizar. Quem vai mexer no código do próprio pipeorc encontra o resto no [README](../../README.md).

## Sumário

1. [Como o sistema funciona](#1-como-o-sistema-funciona)
2. [Antes de começar](#2-antes-de-começar)
3. [Ligar o servidor e abrir a interface](#3-ligar-o-servidor-e-abrir-a-interface)
4. [Tutorial: sua primeira pipeline](#4-tutorial-sua-primeira-pipeline)
5. [Atualizar uma pipeline](#5-atualizar-uma-pipeline)
6. [Incluir mais pipelines](#6-incluir-mais-pipelines) (inclui o construtor de blocos)
7. [Referência: como escrever uma pipeline](#7-referência-como-escrever-uma-pipeline)
8. [Agendamentos e gatilhos](#8-agendamentos-e-gatilhos)
9. [Acompanhar, investigar e limpar runs](#9-acompanhar-investigar-e-limpar-runs) (inclui a Visão geral e os alertas)
10. [Problemas comuns](#10-problemas-comuns)
11. [O que ainda não existe](#11-o-que-ainda-não-existe)
12. [Resumo dos comandos](#12-resumo-dos-comandos)

---

## 1. Como o sistema funciona

O pipeorc roda na sua máquina. Você escreve um arquivo Python comum e marca algumas funções com **tags** (`@extract`, `@test`, `@load`...). O pipeorc lê essas tags, monta o fluxo e executa cada função como um **passo** separado, na ordem certa, guardando logs e resultados.

```
 seu arquivo .py com tags  ──registrar──▶  servidor pipeorc  ──executar──▶  cada passo no seu processo,
 (o código fica com você)                  (guarda a versão)                na ordem dos dados
                                                                            (logs, resultados, histórico)
```

| Palavra | O que é |
|---|---|
| **Pipeline** | O fluxo inteiro: a função marcada com `@pipeline`. Tem um nome único no servidor. |
| **Passo** (ou tarefa) | Uma função marcada com tag. Roda em um processo próprio, isolado dos outros. |
| **Registrar** | Mostrar o arquivo ao servidor. Ele lê as tags e guarda o fluxo como uma **versão**. |
| **Versão** | Uma fotografia do fluxo (passos, ligações, opções, agendamento). Registrar de novo com mudança cria a versão seguinte; sem mudança, nada acontece. |
| **Run** | Uma execução da pipeline, disparada por você ou por um agendamento. |
| **Tentativa** | Cada vez que um passo roda dentro de um run. Com `retries`, um passo que falhou ganha novas tentativas. |
| **Servidor** | O programa que guarda tudo, executa os runs e serve a interface em `http://127.0.0.1:7421`. Só roda pipelines enquanto está ligado. |
| **Pasta de dados** | Onde o servidor guarda banco, configuração, segredos e os arquivos de cada run. Veja abaixo. |

Três regras explicam quase tudo:

1. **Só dados ordenam.** Se o passo B recebe o resultado do passo A, B espera A. Passos sem ligação entre si rodam em paralelo.
2. **`@test` é um portão.** Tudo o que vem depois de um `@test` no fluxo só roda se ele passar.
3. **O fluxo é versionado; o código, não.** O servidor guarda *quais* passos existem e como se ligam. O *conteúdo* de cada função é lido do seu arquivo a cada execução. Por isso mudar só o miolo de uma função não exige registrar de novo (detalhes na [seção 5](#5-atualizar-uma-pipeline)).

**Pasta de dados.** Fica na pasta indicada pela variável de usuário `PIPEORC_HOME`; sem ela, em `%LOCALAPPDATA%\pipeorc`. Dentro dela:

| Item | Conteúdo |
|---|---|
| `config.toml` | Configuração e o **token de acesso** (a senha da interface e da API) |
| `pipeorc.db` | Banco com pipelines, versões, runs e agendamentos |
| `secret.key` | Chave que cifra os segredos. Sem ela os segredos guardados não podem ser lidos |
| `runs\` | Uma pasta por run, com logs, entradas e saídas de cada passo |
| `server.log` | Registro do servidor (o primeiro lugar para olhar quando algo dá "erro interno") |

`pipeorc doctor` mostra qual pasta está em uso.

---

## 2. Antes de começar

Você precisa de:

- O pipeorc instalado (seção "Desenvolvimento" do [README](../../README.md)). A pasta do pipeorc é a que tem o arquivo `pipeorc-menu.cmd`.
- Conhecer o básico de Python: funções, `return`, `import`.

**Como digitar os comandos.** Este guia escreve `pipeorc ...`. Para isso funcionar, abra o PowerShell **na pasta do pipeorc** e rode uma vez por janela:

```powershell
Set-Alias pipeorc "$PWD\.venv\Scripts\pipeorc.exe"
```

Confira:

```powershell
pipeorc --version
```

Sem o alias, troque `pipeorc` por `.venv\Scripts\pipeorc` em todos os comandos.

Há três jeitos de operar o pipeorc. Use o que preferir; eles fazem as mesmas coisas:

| Jeito | Para quem | Como abrir |
|---|---|---|
| **Interface no navegador** | Quem prefere clicar | `http://127.0.0.1:7421` (seção 3) |
| **Menu** `pipeorc-menu.cmd` | Quem quer um atalho no Windows | Dois cliques no arquivo |
| **Linha de comando** | Automação e o que a interface ainda não faz | `pipeorc --help` |

---

## 3. Ligar o servidor e abrir a interface

O servidor precisa estar ligado para registrar, executar e para os agendamentos dispararem.

**Pelo menu:** dois cliques em `pipeorc-menu.cmd` e opção **1**. Ele liga o servidor se precisar e abre o navegador já autenticado.

**Pela linha de comando** (na primeira vez, `pipeorc init` cria a pasta de dados e o token):

```powershell
pipeorc server start --detach
```

```powershell
pipeorc ui
```

`pipeorc ui` abre o navegador **já autenticado**, sem você precisar copiar o token. O navegador guarda o acesso: nas próximas vezes basta abrir `http://127.0.0.1:7421`.

Se aparecer a tela **"Conectar ao pipeorc"** (outro navegador, janela anônima), rode `pipeorc ui` de novo. Ou copie o token para a área de transferência com o comando abaixo e cole na tela, sem aspas:

```powershell
$dados = if ($env:PIPEORC_HOME) { $env:PIPEORC_HOME } else { "$env:LOCALAPPDATA\pipeorc" }
(Select-String -Path "$dados\config.toml" -Pattern '^token = "(.+)"').Matches[0].Groups[1].Value | Set-Clipboard
```

A interface tem três áreas no cabeçalho:

| Área | O que tem |
|---|---|
| **Pipelines** | Lista das pipelines, com versão, agendamento, último run e o botão **Executar**. Clique no nome para ver o grafo, os agendamentos, os parâmetros, as versões e os runs dela |
| **Runs** | Todos os runs, com filtro por pipeline, estado e período. Clique em um para ver passos e logs |
| **Operação** | Registrar ou atualizar uma pipeline, rodar e acompanhar, runs recentes, diagnóstico e o controle do servidor (reiniciar, atualizar, parar) |

![Lista de pipelines](img/pipelines.png)

Para **desligar** o servidor: botão **Parar** em Operação → Servidor, opção 8 do menu, ou `pipeorc server stop`. Para **religar** um servidor parado, use o menu ou a linha de comando; a interface não consegue, porque ela depende do servidor.

---

## 4. Tutorial: sua primeira pipeline

Você vai criar uma pipeline que lê um arquivo de vendas, confere os dados, soma por loja e grava um resumo. Leva uns 15 minutos.

### 4.1 Crie a pasta do projeto e os dados

Crie a pasta `C:\projetos\vendas` e, dentro dela, a pasta `dados` com o arquivo `vendas.csv`:

```
loja,valor
centro,120.0
norte,80.5
centro,49.9
sul,150.0
```

Qualquer pasta serve. Use uma fora de `AppData` e que não mude de lugar: o servidor guarda o caminho do arquivo.

### 4.2 Escreva a pipeline

Crie `C:\projetos\vendas\vendas_diarias.py`:

```python
"""Resumo diário das vendas por loja."""

from pathlib import Path

from pipeorc import extract, load, pipeline, test, transform

PASTA = Path(__file__).resolve().parent  # a pasta deste arquivo


@extract(retries=2, timeout=300)
def ler_vendas(arquivo_vendas="dados/vendas.csv"):
    import csv

    caminho = PASTA / arquivo_vendas
    print(f"lendo {caminho}")
    with open(caminho, encoding="utf-8", newline="") as f:
        vendas = [{"loja": linha["loja"], "valor": float(linha["valor"])} for linha in csv.DictReader(f)]
    print(f"{len(vendas)} vendas lidas")
    return vendas


@test
def validar(vendas):
    assert vendas, "nenhuma venda no arquivo: o resumo anterior foi mantido"
    negativas = [v for v in vendas if v["valor"] < 0]
    assert not negativas, f"{len(negativas)} venda(s) com valor negativo"
    print(f"{len(vendas)} vendas conferidas")


@transform
def resumir(vendas):
    por_loja = {}
    for v in vendas:
        por_loja[v["loja"]] = round(por_loja.get(v["loja"], 0) + v["valor"], 2)
    return {"total": round(sum(por_loja.values()), 2), "por_loja": por_loja}


@load
def gravar(resumo, arquivo_saida="saida/resumo.json"):
    import json

    destino = PASTA / arquivo_saida
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"resumo gravado em {destino}")
    return {"arquivo": str(destino), "total": resumo["total"]}


@pipeline
def vendas_diarias(arquivo_vendas="dados/vendas.csv"):
    """Lê as vendas, confere, resume por loja e grava o resumo."""
    vendas = ler_vendas(arquivo_vendas=arquivo_vendas)
    validar(vendas)
    resumo = resumir(vendas)
    gravar(resumo)


if __name__ == "__main__":
    vendas_diarias()
```

O que cada parte faz:

| Trecho | Efeito |
|---|---|
| `@extract(retries=2, timeout=300)` | Passo que busca dados. Se falhar, tenta mais duas vezes; se passar de 300 segundos, é interrompido |
| `@test` | Portão: `resumir` e `gravar` só rodam se `validar` passar. A mensagem do `assert` é o que aparece no log |
| `@transform` | Passo que transforma dados |
| `@load` | Passo que grava o resultado |
| `vendas = ler_vendas(...)` e `resumir(vendas)` | Passar o resultado de um passo para outro cria a dependência e leva os dados |
| `def vendas_diarias(arquivo_vendas="dados/vendas.csv")` | Parâmetro da pipeline: dá para trocar o valor ao executar |
| `PASTA = Path(__file__).resolve().parent` | Caminhos ficam relativos à pasta do arquivo, e não de onde o comando foi digitado |
| `import csv` dentro do passo | Importações dentro dos passos deixam o registro rápido e mostram erros de biblioteca no log do passo certo |
| O `return` do último passo | Um resumo pequeno, que aparece no histórico do run |
| `if __name__ == "__main__"` | Permite rodar o arquivo direto, sem o servidor (próximo passo) |

### 4.3 Teste sem o servidor

Antes de registrar, rode o arquivo como um script comum. Tudo roda num processo só, sem servidor, e o erro aparece na hora. Na pasta do pipeorc:

```powershell
.venv\Scripts\python C:\projetos\vendas\vendas_diarias.py
```

Resultado esperado:

```
lendo C:\projetos\vendas\dados\vendas.csv
4 vendas lidas
4 vendas conferidas
resumo gravado em C:\projetos\vendas\saida\resumo.json
```

Use o Python do pipeorc (`.venv\Scripts\python`): é ele que tem o `pipeorc` instalado e é nele que os passos rodam.

### 4.4 Registre no sistema

Escolha um dos jeitos:

- **Interface:** Operação → **Registrar ou atualizar**. Cole o caminho completo do arquivo e clique em **Registrar**. Para copiar o caminho no Explorador de Arquivos: Shift + botão direito no arquivo → "Copiar como caminho" (as aspas são ignoradas).
- **Menu:** opção **2** e arraste o arquivo para a janela. Ou arraste o `.py` para cima do `pipeorc-menu.cmd`.
- **Linha de comando:**

```powershell
pipeorc register C:\projetos\vendas\vendas_diarias.py
```

Resposta:

```
✔ vendas_diarias registrada como versão 1 (de vendas_diarias.py)
```

![Registrar pela página Operação](img/operacao.png)

Se o registro mostrar **aviso**, leia: costuma indicar um passo que não se liga a nada ou uma função sem tag chamada dentro da `@pipeline` (ela rodaria no registro, não na execução).

### 4.5 Confira o fluxo

Na interface, clique em **Pipelines** → `vendas_diarias`. O grafo mostra os passos: setas sólidas levam dados; setas tracejadas são ordem sem dados (o portão do `@test`). Pela linha de comando:

```powershell
pipeorc show vendas_diarias
```

![Detalhe da pipeline com o grafo](img/pipeline-detalhe.png)

### 4.6 Execute e acompanhe

- **Interface:** botão **Executar** na lista ou no detalhe da pipeline. A página do run abre e mostra cada passo mudando de estado ao vivo. Clique em um passo para ver o log dele.
- **Menu:** opção **3**.
- **Linha de comando:**

```powershell
pipeorc run vendas_diarias --watch
```

O `--watch` acompanha até o fim e termina com `Run terminou em SUCCESS`.

![Página de um run, com os passos e o log de um deles](img/run.png)

### 4.7 Veja o resultado

O arquivo `C:\projetos\vendas\saida\resumo.json` foi criado:

```json
{
  "total": 400.4,
  "por_loja": {
    "centro": 169.9,
    "norte": 80.5,
    "sul": 150.0
  }
}
```

### 4.8 Veja o portão funcionando

Troque o valor da loja `norte` no CSV para `-80.5`, salve e execute de novo. O passo `validar` falha com `AssertionError: 1 venda(s) com valor negativo`, os passos seguintes ficam **Pulado**, o run termina **Falhou**, e o `resumo.json` anterior continua intacto. Volte o valor para `80.5`.

Repare que você mudou só um dado e **não precisou registrar de novo**.

---

## 5. Atualizar uma pipeline

### O que fazer depois de cada tipo de mudança

| Você mudou | O que fazer | Por quê |
|---|---|---|
| Só o **conteúdo** de uma função de passo (cálculo, `print`, consulta) | **Nada.** O próximo run já usa o código novo | O código é lido do arquivo a cada execução |
| Dados, arquivos de entrada, bibliotecas | Nada | Idem |
| **Passos**: incluiu, tirou, renomeou ou religou | **Registrar de novo** | Muda o fluxo; vira uma versão nova |
| Tag, `retries`, `timeout`, `docker=`, parâmetros da pipeline, descrição, `schedule=` | **Registrar de novo** | Idem |
| **Moveu ou renomeou** a pasta ou o arquivo | **Registrar de novo**, com o caminho novo | O servidor guarda o caminho do arquivo. Até registrar, os runs falham antes de começar, com "o run não começou: o arquivo da pipeline não foi encontrado" e o caminho antigo |
| O **nome** da pipeline (`@pipeline(name=...)` ou o nome da função) | Registrar de novo | Vira **outra** pipeline. A antiga continua no sistema até você excluí-la (veja [Excluir uma pipeline](#excluir-uma-pipeline)) |

Na dúvida, registre de novo: sem mudança no fluxo, a resposta é `= vendas_diarias sem mudanças; continua na versão 1` e nada é alterado.

Registrar de novo é igual a registrar: botão **Registrar de novo** em Operação (a lista "Arquivos já registrados" guarda os caminhos), opção 2 do menu (Enter vazio repete o último arquivo), ou `pipeorc register <arquivo>`.

### Exemplo: incluir um passo, um segredo e um agendamento

Vamos avisar alguém quando o resumo ficar pronto, todo dia útil às 7h. O canal do aviso é um dado sensível, então vai para o **cofre de segredos**.

1. Guarde o segredo no servidor. O comando pede o valor sem mostrá-lo na tela:

```powershell
pipeorc secrets set CANAL_AVISOS
```

2. No arquivo, mude a linha do `import`, inclua o passo `avisar` e troque a `@pipeline`:

```python
from pipeorc import extract, load, notify, pipeline, secret, test, transform
```

```python
@notify
def avisar(gravado, canal):
    # aqui entraria o envio de verdade (e-mail, Teams...) usando `canal`;
    # nunca imprima nem devolva o valor de um segredo
    print(f"aviso enviado: total de {gravado['total']}")


@pipeline(schedule="0 7 * * 1-5")
def vendas_diarias(arquivo_vendas="dados/vendas.csv"):
    """Lê as vendas, confere, resume por loja e grava o resumo."""
    vendas = ler_vendas(arquivo_vendas=arquivo_vendas)
    validar(vendas)
    resumo = resumir(vendas)
    gravado = gravar(resumo)
    avisar(gravado, canal=secret("CANAL_AVISOS"))
```

3. Registre de novo:

```powershell
pipeorc register C:\projetos\vendas\vendas_diarias.py
```

```
✔ vendas_diarias registrada como versão 2 (de vendas_diarias.py)
  agendamento ativo (0 7 * * 1-5); próximo disparo (UTC): 2026-12-08T10:00:00.000Z
  mudanças: adicionadas ['avisar'], removidas [], alteradas []
```

O horário do próximo disparo aparece em UTC na linha de comando (10:00 UTC = 07:00 em Brasília); a interface mostra no horário local.

4. Execute. O passo `avisar` recebe o valor do segredo no argumento `canal`. Se o valor inteiro aparecer num log, ele é trocado por `***`.

Para testar sem o servidor (seção 4.3) com um segredo, defina a variável de ambiente de mesmo nome antes: `$env:CANAL_AVISOS = "valor de teste"`.

### O que acontece com as versões

- A interface lista todas as versões no detalhe da pipeline, com **Ver grafo** para cada uma.
- Um run usa a versão que era a atual quando ele começou. Registrar durante um run não o afeta.
- Versões antigas não são apagadas.

### Excluir uma pipeline

Para tirar uma pipeline do sistema (uma que mudou de nome, uma cópia de teste, uma que não se usa mais):

- **Na interface:** abra a pipeline e clique em **Excluir pipeline**, no alto da página. Confirme em **Sim, excluir**.
- **Pela linha de comando:** responda `y` à pergunta de confirmação (ou use `--yes` para não perguntar).

```powershell
pipeorc delete vendas_diarias
```

Saem do servidor as versões, os agendamentos e o histórico de runs da pipeline, com os logs e as pastas dos runs. **Não dá para desfazer.** O seu arquivo `.py` e os dados que a pipeline gravou não são tocados: para trazer a pipeline de volta, registre o arquivo de novo (ela volta na versão 1, sem histórico).

Enquanto houver um run dela na fila ou em execução, a exclusão é recusada com "Cancele ou espere terminar antes de excluir". Cancele o run ou espere ele acabar.

> Se a pipeline continua num arquivo que você registra (uma pasta inteira, por exemplo), ela volta no próximo registro. Tire a `@pipeline` do arquivo, ou o arquivo da pasta, antes de excluir.

---

## 6. Incluir mais pipelines

- **Outro arquivo ou outro projeto:** escreva e registre do mesmo jeito. Cada `@pipeline` precisa de um **nome único** no servidor: se dois arquivos usarem o mesmo nome, cada registro substitui a versão atual pela do último arquivo registrado, sem aviso. Isso inclui cópias de teste (`vendas_diarias_copia.py`) deixadas numa pasta que você registra inteira.
- **Várias pipelines no mesmo arquivo:** um arquivo pode ter quantas funções `@pipeline` quiser, e elas podem reaproveitar os mesmos passos. Um registro inclui todas. Use isso para variações que mudam a **fonte** dos dados (uma pipeline de produção e uma de demonstração, por exemplo), já que o corpo de uma `@pipeline` não pode ter `if`.
- **Uma pasta inteira:** registre a pasta. Entram todos os `.py` dela, menos os que começam com `_` (use `_` para módulos auxiliares).

```powershell
pipeorc register C:\projetos\vendas
```

Para adaptar um projeto Python que **já existe** (um script, um ETL, um gerador de relatório), escreva um arquivo de entrada na raiz do projeto, como o `vendas_diarias.py`, cujos passos chamam as funções que o projeto já tem. Não reescreva a lógica do projeto.

### Montar uma pipeline no construtor (sem arquivo)

Para pipelines curtas dá para montar tudo na interface, sem escrever um `.py`. Na lista de pipelines, clique em **Nova pipeline**.

1. **Nome, descrição e agendamento.** O nome segue a mesma regra das tags (letras, números e `_`) e não muda depois do primeiro salvamento. O agendamento é opcional e usa o mesmo cron da seção 8.
2. **Blocos.** Clique num tipo da faixa **Blocos**, acima do desenho (ou use Enter): extração, teste, transformação, carga, notificação, passo ou contêiner. O bloco chega com um código inicial. O nome do bloco é o nome da função; renomear o bloco muda a linha `def` e as ligações juntos. Ramificação e espera aparecem com o aviso "semântica na Sprint 4" e ainda não mudam o fluxo.
3. **Código.** O editor fica abaixo do desenho. Cada parâmetro da função vira uma **entrada** do bloco; o que ela devolve é a saída. Parâmetro com valor padrão pode ficar sem ligação; `*args` e `**kwargs` não são aceitos. Erro de sintaxe aparece sublinhado na linha e na lista de problemas.
4. **Ligações de dados.** Arraste a bolinha de saída de um bloco até uma entrada de outro. Sem mouse, faça o mesmo em **Propriedades**: em cada parâmetro, escolha "saída do bloco …", um **valor** fixo (número, `true`/`false`, lista ou objeto em JSON; o resto vira texto; segredo como `${secret:NOME}`) ou o valor padrão da função. Uma ligação que formaria um ciclo é recusada.
5. **Ordem sem dados.** Em **Esperar por**, escolha um bloco que precisa terminar antes, sem passar dados (é o `wait_for` das tags; aparece tracejado). Um bloco adicionado depois de um **teste** já sai esperando por ele, como o portão da seção 4.8, com o selo "portão". Para desligar o portão de um bloco, remova o teste da lista dele.
6. **Onde roda e tentativas.** Em Propriedades: tentativas extras, limite de tempo, e **Local** (o Python do servidor, o padrão) ou **Docker** com imagem e variáveis de ambiente. O bloco de contêiner tem só imagem e comando.
7. **Salvar.** O painel **Antes de salvar** lista o que impede salvar, cada item apontando o bloco; o servidor confere a pipeline enquanto você edita. Salve com o botão ou Ctrl+S. Cada salvamento com mudança cria uma **versão nova**; sem mudança, nada é criado. Desfazer e refazer: Ctrl+Z e Ctrl+Y (até 50 passos). Sair da tela com mudanças não salvas pede confirmação.
8. **Executar.** Depois de salvar, **Executar** roda a versão salva e mostra o run na mesma tela: cada bloco muda de cor conforme o estado. Clique num bloco para ver o log dele.
9. **Pipelines longas.** O desenho não encolhe os blocos até ficarem ilegíveis: quando não cabe, ele mostra o bloco em que você está trabalhando e avisa para arrastar o fundo para ver o resto. O botão de enquadrar, no canto do desenho, mostra tudo de uma vez.
10. **Versões e exportação.** O quadro **Versões** compara duas versões quaisquer (blocos adicionados, removidos e alterados). **Exportar IR/YAML** mostra a definição salva para copiar ou baixar.

Pipelines vindas de código aparecem do mesmo jeito em **Ver como blocos**, no detalhe da pipeline, mas só para leitura: o código mostrado é o do arquivo, e para mudar é preciso editar o `.py` e registrar de novo.

Limites: 64 KB de código por bloco e 100 blocos por pipeline. Um nome usado por uma pipeline de código não pode ser usado no construtor, e o contrário também vale: o servidor responde "Já existe uma pipeline … Escolha outro nome ou exclua a pipeline antes". As bibliotecas disponíveis num bloco Local são as do Python do servidor; para outras, rode o bloco em Docker com uma imagem que as tenha.

---

## 7. Referência: como escrever uma pipeline

### Tags

| Tag | Use para | Observação |
|---|---|---|
| `@extract` | Buscar dados (arquivo, banco, API) | |
| `@test` | Conferir dados antes de seguir | É **portão**: tudo o que é chamado depois dele no fluxo espera por ele |
| `@transform` | Transformar dados | |
| `@load` | Gravar ou publicar o resultado | |
| `@notify` | Avisar alguém | |
| `@step` | Qualquer outra coisa | |
| `@branch` | Escolher por qual caminho o fluxo segue | Veja [Ramificação](#ramificação-branch) |
| `@wait(interval=, max_wait=)` | Esperar uma condição (arquivo chegar, tabela atualizar) | Veja [Espera por condição](#espera-por-condição-wait) |
| `@container(image=..., command=...)` | Rodar um comando numa imagem Docker, sem Python | Precisa do Docker Desktop. Exemplo em [exemplos/etl_docker.py](../../exemplos/etl_docker.py) |
| `@pipeline` | A função que descreve o fluxo | Opções: `name=`, `schedule=`, `description=` (sem `description`, vale a docstring) |

Fora `@test`, `@branch` e `@wait`, as tags só mudam a cor e o rótulo no grafo: todas executam do mesmo jeito. Plugins instalados podem acrescentar tipos (veja [Plugins](#plugins)).

### Opções de um passo

```python
@extract(retries=2, timeout=300)
```

| Opção | Valor | Efeito |
|---|---|---|
| `retries` | inteiro ≥ 0 | Novas tentativas se o passo falhar, com espera crescente entre elas (1 s, 2 s, 4 s... até 30 s). **Qualquer** falha é repetida: não use em passo que faz login com senha ou envia mensagem |
| `timeout` | segundos, inteiro ≥ 1 | Interrompe o passo que passar do tempo |
| `name` | texto | Nome do passo, se não quiser o nome da função |
| `docker` | nome de imagem, ex. `"python:3.12-slim"` | Roda o passo num contêiner Docker. A imagem precisa ter as bibliotecas que o passo usa |

### Ramificação (`@branch`)

O passo `@branch` decide, pelo que devolve, quais dos passos **logo depois dele** seguem. Os outros ficam **Pulado** (esmaecidos na interface, com "ramo não escolhido" na dica), junto com o que vem depois deles. O run termina com **Sucesso** mesmo assim.

| O passo devolve | Segue |
|---|---|
| O nome de um passo (`"grande"`) | Só esse passo |
| Uma lista de nomes (`["a", "b"]`) | Esses passos |
| `None` | Nenhum |
| `True` ou `False` | Os passos listados em `on_true` ou em `on_false` |

```python
@branch
def decidir(n):
    return "grande" if n > 3 else "pequeno"


@branch(on_true="aprovar", on_false=["recusar"])
def conferir(valor):
    return valor >= 3
```

No fluxo, ligue cada ramo ao `branch`, passando o resultado ou com `wait_for=`: `grande(escolha)` e `pequeno(wait_for=escolha)`. Um passo que recebe dados de dois ramos (junção) roda com `None` no lugar do ramo pulado.

### Espera por condição (`@wait`)

O passo `@wait` roda a cada `interval` segundos até devolver verdadeiro, ou até passar de `max_wait` segundos (aí falha, sem novas tentativas). Os padrões são 60 s e 3600 s.

```python
@wait(interval=60, max_wait=7200)
def arquivo_pronto(caminho):
    import os

    return os.path.exists(caminho)
```

Entre uma verificação e outra o passo fica **Aguardando condição**, não ocupa vaga de execução, e a página do run mostra a hora da próxima verificação e quantas já foram feitas. Cada verificação aparece no log.

### O corpo da `@pipeline`

O corpo da função `@pipeline` **não processa dados**: ele só descreve quem chama quem. Quando você registra, o pipeorc executa esse corpo com valores de mentira para desenhar o fluxo. Por isso:

- Coloque nele **só chamadas a passos**.
- Passe o resultado de um passo para outro para criar a ligação: `resumo = resumir(vendas)`.
- Para impor ordem sem passar dados, use `wait_for=`: `avisar(wait_for=gravado)`.
- Valores fixos podem ser passados direto (`gravar(resumo, arquivo_saida="saida/x.json")`), desde que sejam texto, número, lista ou dicionário.
- **Não use** `if`, `for`, `len()`, `[ ]`, `.atributo`, comparações ou contas com o resultado de um passo ou com um parâmetro. O registro recusa com uma mensagem explicando. Essa lógica vai para dentro de um passo.
- Se o mesmo passo for chamado duas vezes, o segundo vira `nome_2`.

### Dados entre passos

Cada passo roda em um processo próprio: nada em memória passa de um para outro. O que um passo devolve com `return` é **gravado em disco** na pasta do run e entregue ao passo seguinte.

- Texto, número, lista e dicionário são gravados como JSON e **aparecem no histórico** (interface e API).
- Outros tipos (data, DataFrame, objetos) são gravados como arquivo pickle e também chegam ao passo seguinte.
- Não devolva dados pessoais nem conjuntos de dados enormes como JSON. Deixe o tratamento pesado dentro de um passo e faça o último passo devolver um **resumo pequeno** (caminho do arquivo, contagens).

### Caminhos e pasta de trabalho

Cada passo roda com a **pasta do arquivo da pipeline** como pasta de trabalho. Mesmo assim, prefira `Path(__file__).resolve().parent`, como no tutorial: o caminho fica certo também quando você testa o arquivo de outra pasta.

Evite caminhos do Windows com `\` dentro de textos comuns do Python (`"C:\projetos\vendas"`): `\v` vira outro caractere. Use `/`, `Path(...)` ou texto cru (`r"C:\projetos\vendas"`).

### Bibliotecas (pandas, requests...)

Os passos rodam no **Python do pipeorc** (o `.venv` da pasta do pipeorc), um só para todas as pipelines. Instale nele o que suas pipelines usam:

```powershell
.venv\Scripts\python -m pip install pandas
```

Se o projeto tem um `requirements.txt`:

```powershell
.venv\Scripts\python -m pip install -r C:\projetos\vendas\requirements.txt
```

Depois confira se nada conflita:

```powershell
.venv\Scripts\python -m pip check
```

Importe as bibliotecas **dentro** dos passos, não no topo do arquivo: o registro fica rápido e, se faltar uma biblioteca, o erro aparece no log do passo que precisa dela.

### Segredos

Senhas, tokens e endereços com credencial vão para o **cofre** do servidor, cifrado com a chave `secret.key`:

```powershell
pipeorc secrets set NOME
```

```powershell
pipeorc secrets list
```

```powershell
pipeorc secrets rm NOME
```

No fluxo, use `secret("NOME")` como argumento do passo: `conectar(senha=secret("DB_SENHA"))`. O valor nunca fica no arquivo nem na versão registrada; o servidor o entrega só ao passo, na hora de executar, e troca por `***` o valor que aparecer inteiro nos logs. Mesmo assim, não imprima nem devolva segredos: um pedaço do valor não é escondido, e o que o passo devolve fica gravado. Se um segredo usado pela pipeline não existir, o run nem começa e a mensagem lista o que falta. O cofre não aceita valor vazio. Cada pasta de dados tem o seu cofre.

### Parâmetros da pipeline

Os argumentos da função `@pipeline` viram parâmetros, e todos precisam de valor padrão. Para executar com outro valor:

```powershell
pipeorc run vendas_diarias -p arquivo_vendas=dados/outro.csv --watch
```

O botão **Executar** da interface e os agendamentos sempre usam os valores padrão.

### Runs ao mesmo tempo

Por padrão, cada pipeline roda **um run por vez**; outros ficam na fila. Para permitir mais, mude o campo **Runs simultâneos** no detalhe da pipeline ou use:

```powershell
pipeorc configure vendas_diarias --max-parallel-runs 2
```

### Plugins

Plugins são pacotes Python que acrescentam tipos de passo, executores, conectores ou canais de alerta. Instale no Python do pipeorc e reinicie o servidor:

```powershell
.venv\Scripts\python -m pip install C:\caminho\do\plugin
```

Os tipos do plugin aparecem na paleta do construtor, na seção **De plugins**, e no código como tag com o prefixo do plugin:

```python
from pipeorc.tags import exemplo


@exemplo.sql
def total(con):
    ...
```

`pipeorc doctor` lista os plugins carregados e, para os que ficaram de fora, o motivo (erro ao importar, versão do pipeorc incompatível). Um plugin com problema não impede o servidor de subir. Há um plugin de exemplo, com o passo a passo para criar o seu, em [exemplos/plugin-exemplo](../../exemplos/plugin-exemplo/README.md).

---

## 8. Agendamentos e gatilhos

Há duas formas de agendar:

| Forma | Como | Observação |
|---|---|---|
| **No código** | `@pipeline(schedule="0 7 * * 1-5")` e registrar | Aparece como origem **código**. Cada registro reaplica o horário do código. Tirar o `schedule=` e registrar **desabilita** o agendamento |
| **Na interface ou na linha de comando** | Detalhe da pipeline → **Novo agendamento**, ou `pipeorc schedules add vendas_diarias "0 7 * * 1-5"` | Aparece como origem **manual**. Uma pipeline pode ter vários |

O horário é uma expressão **cron** de 5 campos: minuto, hora, dia do mês, mês, dia da semana.

| Cron | Quando dispara |
|---|---|
| `0 6 * * *` | Todo dia às 06:00 |
| `0 7 * * 1-5` | De segunda a sexta às 07:00 |
| `*/30 * * * *` | A cada 30 minutos |
| `0 6 1 * *` | Todo dia 1º do mês às 06:00 |
| `0 18 * * 5` | Toda sexta às 18:00 |

O fuso padrão é o da máquina. Ao criar pela interface você vê os próximos três disparos antes de salvar.

Opções de cada agendamento:

| Opção | Valores |
|---|---|
| **Disparos perdidos** (servidor desligado no horário) | **Pular** (padrão), **Executar uma vez** ao religar, **Executar todos** (até um limite) |
| **Sobreposição** (o run anterior ainda está rodando) | **Pular** (padrão) ou colocar na **fila** |

Para parar de disparar, **desabilite** (chave na interface ou `pipeorc schedules disable <id>`). Desabilitar vale também nos próximos registros. Excluir um agendamento de origem código não adianta enquanto o `schedule=` estiver no arquivo: ele volta no próximo registro.

```powershell
pipeorc schedules list
```

**Agendamentos só disparam com o servidor ligado.**

### Gatilhos

Além do horário, um run pode ser disparado por:

| Gatilho | Como criar | Como funciona |
|---|---|---|
| **Webhook** | Detalhe da pipeline → quadro **Gatilhos** → **Novo webhook**, ou `pipeorc triggers add <nome> --webhook` | O sistema mostra uma URL **uma vez só**; guarde-a. Um `POST` nessa URL dispara um run; o corpo JSON, se houver, vira os parâmetros (`{"arquivo_vendas": "dados/outro.csv"}`). A URL já leva o token: não precisa do token do servidor |
| **Ao concluir outra pipeline** | Quadro **Gatilhos** → **Rodar ao concluir**, ou `pipeorc triggers add <nome> --after <outra>` | Roda esta pipeline quando a outra terminar com sucesso; com `--on any` (ou "qualquer término" na tela), roda em qualquer resultado. O run mostra "outra pipeline: run X", com link |

```powershell
pipeorc triggers list vendas_diarias
```

Perdeu a URL do webhook? Remova o gatilho (`pipeorc triggers rm vendas_diarias <id>`) e crie outro. Gatilhos que formariam um ciclo (A dispara B, que dispara A) são recusados.

---

## 9. Acompanhar, investigar e limpar runs

### Estados

| Estado | Significado |
|---|---|
| Pendente / Na fila | Esperando a vez (limite de runs simultâneos ou passos anteriores) |
| Executando | Rodando agora |
| Aguardando nova tentativa | Falhou e vai tentar de novo (`retries`); a página do run mostra quando |
| Aguardando condição | Passo `@wait` esperando a próxima verificação |
| Sucesso | Terminou bem |
| Falhou | Deu erro (o run falha se algum passo falhar) |
| Pulado | O passo não rodou porque um passo anterior falhou, ou porque o `@branch` escolheu outro ramo (esmaecido) |
| Cancelado | Alguém cancelou |

### Visão geral

A página **Visão geral** (primeiro item do menu, e a que abre primeiro) mostra, para cada pipeline, a taxa de sucesso e as durações típica (p50) e longa (p95) dos últimos 50 runs, quantos estão na fila e o último run; embaixo, os 10 últimos runs com falha, com link. O detalhe de cada pipeline tem o mesmo quadro, **Métricas**.

### Alertas de falha

Para ser avisado quando um run falhar, abra o detalhe da pipeline → quadro **Alertas** → escolha **E-mail** ou **Webhook**, informe o destino e adicione. Use **Testar** para conferir. Pela linha de comando:

```powershell
pipeorc alerts add vendas_diarias email voce@empresa.com
```

```powershell
pipeorc alerts test <id>
```

O alerta traz a pipeline, o passo que falhou, o erro, o fim do log e o link do run. Cada envio fica registrado na página do run; se o envio falhar, o run não muda. O destino pode vir do cofre: `${secret:NOME}`.

O e-mail precisa do servidor de saída no `config.toml` da pasta de dados (reinicie o servidor depois):

```toml
[alerts.smtp]
host = "smtp.empresa.com"
port = 587
user = "pipeorc@empresa.com"
password = "${secret:SMTP_SENHA}"
sender = "pipeorc@empresa.com"
tls = "starttls"   # starttls, ssl ou none

[server]
public_url = "http://servidor:7421"   # endereço usado no link do alerta
```

### Quando um run falha

1. Abra o run na interface (**Runs** → o run) e clique no passo com **Falhou**. A coluna **Erro** mostra a exceção (`ConnectionError: ...`); o log mostra o erro completo, começando pela linha do **seu** código.
2. Pela linha de comando:

```powershell
pipeorc runs
```

```powershell
pipeorc logs <id do run> <passo>
```

3. Corrija o arquivo. Se a mudança foi só dentro de funções, execute de novo (**Executar de novo**, na página do run). Se mudou o fluxo, registre antes.

Para cancelar um run em andamento: botão **Cancelar** na página do run, ou `pipeorc runs cancel <id do run>`.

### Onde ficam os arquivos de um run

`<pasta de dados>\runs\<id do run>\<passo>\attempt-<n>\`, com `log.txt` (o log), `inputs.json` e `outputs.json` (o que entrou e saiu) e `artifacts\` (resultados gravados como arquivo). O pipeorc não grava valores de segredo ali; só o seu código pode fazer isso, se devolver um segredo com `return`.

### Limpar runs antigos

O histórico e as pastas dos runs ficam guardados até você limpar. Veja antes o que seria apagado:

```powershell
pipeorc runs prune --keep 3 --dry-run
```

Depois rode sem `--dry-run`. `--keep N` mantém os N runs mais recentes de cada pipeline; `--days N` apaga os terminados há mais de N dias. Para limpar automaticamente, ajuste a seção `[retention]` do `config.toml` (`days` e `max_runs_per_pipeline`) e reinicie o servidor.

---

## 10. Problemas comuns

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| "Não foi possível falar com o servidor" / nada abre em `127.0.0.1:7421` | Servidor desligado | Menu opção 1, ou `pipeorc server start --detach`. Confira com `pipeorc server status` |
| "O servidor recusou o token" | Token de outra pasta de dados, ou colado com aspas | `pipeorc ui` abre já autenticado |
| Página em branco ou "Not Found" | Interface não compilada | Menu opção 7 (precisa do Node 20 ou superior) |
| Registro falha com `TagError` | Regra do corpo da `@pipeline` quebrada (`if`, `for`, parâmetro sem valor padrão...) | Leia a mensagem: ela diz o passo e o que fazer. Veja a [seção 7](#o-corpo-da-pipeline) |
| Registro falha com "Não foi possível importar" | Erro no arquivo, ou importação pesada no topo | Rode o arquivo direto (seção 4.3) para ver o erro; leve os `import` de bibliotecas para dentro dos passos |
| "Nenhuma pipeline com @pipeline encontrada" | Arquivo sem `@pipeline`, ou o caminho aponta para outro arquivo | Confira o arquivo e o caminho |
| Passo falha com `ModuleNotFoundError` | Biblioteca não instalada no Python do pipeorc | `.venv\Scripts\python -m pip install <biblioteca>` |
| "o run não começou: segredo(s) inexistente(s)" | Segredo não cadastrado neste servidor | `pipeorc secrets set NOME` |
| "o run não começou: o arquivo da pipeline não foi encontrado: ..." | A pasta ou o arquivo da pipeline mudou de lugar, foi renomeado ou apagado | Registre de novo no caminho novo: `pipeorc register <caminho novo>` |
| "Cancele ou espere terminar antes de excluir" | Tentou excluir uma pipeline com run na fila ou em execução | Cancele o run (`pipeorc runs cancel <id>`) ou espere terminar |
| `SyntaxWarning: invalid escape sequence` no log | Caminho com `\` num texto comum do Python | Use `/`, `Path(...)` ou `r"..."` |
| A saída não aparece onde esperava | Caminho relativo à pasta errada | Use `Path(__file__).resolve().parent`; o último passo pode devolver o caminho gravado |
| Registrar uma pasta cria várias versões seguidas da mesma pipeline, ou a versão atual mostra passos de outro arquivo | Dois arquivos com `@pipeline` de mesmo nome | Dê nomes diferentes (`@pipeline(name="...")`) ou tire a cópia da pasta, e registre de novo o arquivo certo |
| O agendamento não disparou | Servidor desligado no horário, ou agendamento desabilitado | `pipeorc schedules list`; veja "Disparos perdidos" na [seção 8](#8-agendamentos-e-gatilhos) |
| O alerta não chegou | `[alerts.smtp]` ausente ou errado, ou o webhook recusou | **Testar** no quadro Alertas mostra o erro; o envio também aparece na página do run |
| O webhook de entrada responde 404 | Token errado ou gatilho removido | Crie outro webhook |
| Um tipo de plugin não aparece na paleta | Plugin não instalado no Python do pipeorc, ou recusado | `pipeorc doctor` mostra o motivo; reinicie o servidor depois de instalar |
| `pipeorc` dá erro ao iniciar depois de atualizar o código | O ponto de entrada mudou na 0.5.0 | Menu opção **Atualizar**, ou `.venv\Scripts\python -m pip install -e .` |
| O menu e o terminal mostram dados diferentes, ou o banco acusa `database disk image is malformed` | Duas pastas de dados. Programas instalados como pacote do Windows (MSIX) enxergam uma cópia privada de `%LOCALAPPDATA%` | Defina a variável de usuário `PIPEORC_HOME` com uma pasta fora de `AppData` e use só ela; `pipeorc doctor` mostra a pasta em uso |
| Qualquer outra coisa | | `pipeorc doctor` e o fim do `server.log` na pasta de dados |

---

## 11. O que ainda não existe

O pipeorc está em desenvolvimento (versão 0.5.0). Hoje:

- **O construtor não edita executores de plugin**: mostra e preserva o que veio do código.
- **Gatilho "ao concluir outra pipeline" não tem tag no código**: crie pela interface, pela CLI ou pela API.
- **Pipeline do construtor não vira arquivo `.py`.** A exportação dá a IR em YAML ou JSON, não o código com tags.
- **Parâmetros e segredos não são editados pela interface.** Use `pipeorc run ... -p` e `pipeorc secrets`.
- **Um só Python para todas as pipelines.** Projetos com bibliotecas em versões incompatíveis entre si não convivem; nesse caso, rode o passo em Docker (`docker="imagem"`).

---

## 12. Resumo dos comandos

| Para | Comando |
|---|---|
| Criar a pasta de dados (primeira vez) | `pipeorc init` |
| Ligar / ver / parar o servidor | `pipeorc server start --detach` · `pipeorc server status` · `pipeorc server stop` |
| Abrir a interface autenticada | `pipeorc ui` |
| Registrar ou atualizar | `pipeorc register <arquivo.py ou pasta>` |
| Listar e detalhar pipelines | `pipeorc pipelines` · `pipeorc show <nome>` |
| Excluir uma pipeline (com versões, agendamentos e runs) | `pipeorc delete <nome>` |
| Executar e acompanhar | `pipeorc run <nome> [-p chave=valor] --watch` |
| Ver runs e logs | `pipeorc runs` · `pipeorc logs <id> [passo] [--follow]` (sem passo, `--follow` segue todos) |
| Cancelar um run | `pipeorc runs cancel <id>` |
| Limpar runs antigos | `pipeorc runs prune --keep N [--dry-run]` |
| Segredos | `pipeorc secrets set NOME` · `pipeorc secrets list` · `pipeorc secrets rm NOME` |
| Agendamentos | `pipeorc schedules list` · `add <nome> "<cron>"` · `enable <id>` · `disable <id>` · `rm <id>` |
| Gatilhos | `pipeorc triggers list <nome>` · `add <nome> --webhook` · `add <nome> --after <outra> [--on any]` · `rm <nome> <id>` |
| Alertas de falha | `pipeorc alerts list <nome>` · `channels` · `add <nome> <canal> <destino>` · `test <id>` · `rm <nome> <id>` |
| Runs simultâneos | `pipeorc configure <nome> --max-parallel-runs N` |
| Diagnóstico | `pipeorc doctor` |
| Ajuda de qualquer comando | `pipeorc <comando> --help` |
