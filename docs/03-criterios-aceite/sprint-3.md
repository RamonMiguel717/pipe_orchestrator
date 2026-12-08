# Critérios de aceite — Sprint 3: construtor de blocos v1 (Fluxo B)

| Campo | Valor |
|---|---|
| Status | Critérios `Aprovado` (Gate 3 em 2026-11-23); DoR `Aprovado` pelo PO em 2026-12-07; **gate da Sprint 3 aprovado com ressalva em 2026-12-08** |
| Versão | 1.1 |
| Data | 2026-12-07 |
| Tamanho | G |
| Blocos | B04, B08, B02, B07 |

## Objetivo

Criar uma pipeline inteira dentro do app: blocos tipados, código em cada bloco, ligações, salvar como IR e executar. Pipelines vindas de tags aparecem como blocos.

## Pré-condições (DoR da sprint)

- Sprints 0 e 2 aprovadas (IR, API de registro, execução e histórico estáveis). ✔ (gates em 2026-11-25 e 2026-11-30; a Sprint 1 também, em 2026-12-06)
- Modelos de código por tipo de ação escritos (texto inicial de cada bloco). ✔ [Modelos de código por tipo](#modelos-de-código-por-tipo), aprovados pelo PO em 2026-12-07.
- Decisões de DoR aprovadas pelo PO: ✔ [DoR-1 a DoR-11](#decisões-de-dor-aprovadas-pelo-po-2026-12-07), em 2026-12-07.

## Itens herdados da Sprint 1 (gate de 2026-12-06)

| Origem | Item | Onde entra |
|---|---|---|
| Proposta P-1 (aceita) | Quando o run não começa (executor indisponível ou segredo inexistente), cada passo pulado mostra só "o run não começou"; o motivo completo aparece uma vez, no run (API, `run --watch` e interface) | Início da sprint, antes dos critérios do construtor |
| Débitos D-9 e D-16 | Cruzamentos em grafos largos; altura fixa do grafo | Junto com o grafo do construtor |
| Débito D-11 | A interface não reabre `/events` depois de o servidor reiniciar | Item técnico da sprint |
| Débito D-17 | A CLI mostra horários em UTC (agendamentos e `pipeorc runs`) | Item técnico da sprint |
| Débito D-22 (decidido pelo PO em 2026-12-07: opção A) | O `doctor` confere se a pasta de dados e as pastas dos projetos registrados estão compartilhadas com o Docker Desktop (*Settings → Resources → File sharing*) quando ele roda sem WSL2, e diz como compartilhar | Item técnico da sprint |

## Trabalho fora de sprint que entra na base da Sprint 3

Feito a pedido do PO entre a Sprint 1 e a Sprint 3 (CHANGELOG, "[Não lançado]"): página **Operação** na interface, Guia do usuário, exclusão de pipeline (botão e `pipeorc delete`) e mensagem clara quando o arquivo da pipeline muda de lugar. A Sprint 3 começa em cima desse trabalho; a DoR-7 abaixo usa a exclusão de pipeline.

## Critérios

| ID | Bloco | Critério | Verificação | Status |
|---|---|---|---|---|
| S3-01 | B04 | Paleta com os tipos de ação do núcleo (`step`, `test`, `extract`, `transform`, `load`, `notify`, `container`; `branch` e `wait` com aviso "semântica na Sprint 4"), cada um com ícone, cor e modelo de código | `tests/e2e/test_builder_palette.py` | Aceito |
| S3-02 | B04 | Criar pipeline nova (nome, descrição, agendamento opcional); adicionar bloco a partir da paleta; renomear; remover; desfazer/refazer | `tests/e2e/test_builder_crud.py` | Aceito |
| S3-03 | B04 | Editor de código por bloco (Monaco) com realce Python, modelo por tipo, e a assinatura da função definindo as **portas de entrada** (parâmetros) e a **porta de saída** (retorno) | `tests/e2e/test_builder_editor.py` | Aceito |
| S3-04 | B04 | Ligações: arrastar da saída de um bloco para um parâmetro de outro cria aresta de **dados** (`inputs`); ligação de **ordem** (equivale a `wait_for`) disponível por ação explícita e desenhada tracejada; `@test` como portão aplicado automaticamente aos blocos criados depois dele (com indicação visual e possibilidade de desligar) | `tests/e2e/test_builder_edges.py` | Aceito |
| S3-05 | B04 | Propriedades do bloco: `retries`, `timeout`, executor (Local / Docker + imagem + env), `params` literais, `name` | `tests/e2e/test_builder_props.py` | Aceito |
| S3-06 | B04 | Validação no cliente antes de salvar: ciclo, parâmetro sem ligação nem valor padrão, nome duplicado, Docker sem imagem; mensagens em pt-BR apontando o bloco | `web/tests/builderValidation.test.ts` (os testes da interface ficam em `web/tests`) | Aceito |
| S3-07 | B07 | `POST /api/v1/pipelines:validate` valida uma IR sem salvar e devolve erros no formato único; o construtor o usa | `tests/integration/test_validate_endpoint.py` | Aceito |
| S3-08 | B04 | Salvar gera IR com `source.kind = builder` e `code.kind = inline` e chama o **mesmo** endpoint de registro; cada salvamento com conteúdo diferente cria nova versão; histórico de versões com diferença entre duas versões (blocos adicionados/removidos/alterados) | `tests/integration/test_builder_save.py`, `tests/e2e/test_versions.py` | Aceito |
| S3-09 | B04 | Executar a partir do construtor e acompanhar o run na mesma tela, com o estado de cada bloco colorido em tempo real | `tests/e2e/test_builder_run.py` + Demo | Aceito |
| S3-10 | B04 | Pipeline vinda de tags é exibida como blocos **somente leitura**: código do módulo mostrado no editor em modo leitura, origem indicada, botão "Exportar IR/YAML"; tentativa de edição explica que a origem é o código | `tests/e2e/test_tags_readonly.py` | Aceito |
| S3-11 | B05 | Código inline com erro de sintaxe: linha apontada no editor e no erro de registro; limite de tamanho por bloco aplicado com mensagem | `tests/integration/test_inline_errors.py` | Aceito |
| S3-12 | B02 | Equivalência ampliada: três pipelines de referência (linear, fan-out/fan-in, com teste e `wait_for`) criadas via tags e via construtor geram IR semanticamente idêntica; o teste roda no `check` | `tests/equivalence/test_fixtures.py` | Aceito |
| S3-13 | B04 | Teste de ponta a ponta: criar pipeline com 3 blocos (extract → test → load em Docker), ligar, salvar, executar, ver sucesso e logs | `tests/e2e/test_builder_flow.py` | **Ressalva** (gate de 2026-12-08): a variante Local passou; a variante com o `load` no Docker está escrita (`@pytest.mark.docker`) e não rodou, porque o Docker Desktop desta máquina está travado. Vai para a Sprint 4 |
| S3-14 | B08 | Acessibilidade básica do construtor: operações principais por teclado; contraste dos tipos de ação verificado | Inspeção com lista de verificação; `tests/e2e/test_builder_keyboard.py` (teclado e nomes em português para leitor de tela) e `web/tests/typeContrast.test.ts` (contraste WCAG de cada tipo) | Aceito |

## Decisões de DoR aprovadas pelo PO (2026-12-07)

Cada uma fecha uma pergunta que, sem resposta, apareceria no meio da sprint (DoR §3). O PO aprovou todas como propostas; a última coluna registra a alternativa descartada.

| # | Decisão | Por quê | Alternativa descartada |
|---|---|---|---|
| DoR-1 | **Monaco empacotado com a interface**, sem CDN, carregado só na rota do construtor. Funciona sem internet. A interface cresce alguns MB (medido e registrado na nota de implementação) | Local-first: o `@monaco-editor/react` busca o editor num CDN por padrão; aqui ele vem do pacote `monaco-editor` local. O ADR-0007 já prevê carga sob demanda | CodeMirror 6 (bem menor), mas muda o ADR-0007 |
| DoR-2 | **O nome do bloco é o id da tarefa** (letras, números e `_`, começando por letra ou `_`) e é também o nome da função no código. Renomear atualiza a linha `def` e as ligações. O "`name`" do S3-05 é esse nome | Igual às tags (nome da função = id); nada muda na IR | Rótulo livre separado do id: exige campo novo na IR (contrato) |
| DoR-3 | **A posição dos blocos não vai para a IR.** O desenho é automático (o mesmo layout do grafo de leitura); mover um bloco não cria versão | A IR continua só semântica, e o teste de equivalência tags ≡ blocos segue valendo; arrastar não muda o hash | Guardar posições numa tabela à parte (depois do V1) |
| DoR-4 | **Portas vêm da assinatura.** Cada parâmetro da função é uma porta de entrada; parâmetro com valor padrão pode ficar sem ligação; `*args` e `**kwargs` são recusados. A interface lê a assinatura para mostrar as portas na hora; o `:validate` (S3-07) confere com `ast` no servidor e é quem decide | Mesmas regras das tags; o servidor evita divergência de um analisador em TypeScript | Só o servidor lê a assinatura (portas aparecem com atraso) |
| DoR-5 | **Portão do `@test`:** um bloco adicionado depois de um `@test` ganha ligação de ordem para ele (tracejada, com ícone de portão); a ligação pode ser desligada por bloco | Vira o `after` da IR, como nas tags | Ligação de portão só manual |
| DoR-6 | **Limites:** 64 KB de código por bloco e 100 blocos por pipeline, com mensagem em pt-BR apontando o bloco | Evita IR gigante no banco e no `task.json`; folga grande para uso real | Outros valores, ajustáveis no `config.toml` |
| DoR-7 | **Nome em uso por outra origem é recusado:** salvar no construtor com o nome de uma pipeline vinda de código responde 409 ("já existe uma pipeline com esse nome vinda de código"), e registrar código com o nome de uma pipeline do construtor também. Para trocar a origem, exclua a pipeline antes | Hoje o registro troca a origem em silêncio e mistura as versões das duas | Permitir a troca com confirmação |
| DoR-8 | **Sem rascunho no servidor.** Sair da tela com mudanças não salvas pede confirmação. Desfazer e refazer (Ctrl+Z / Ctrl+Y) valem durante a edição, até 50 passos | Cada "Salvar" já é uma versão; rascunho no servidor seria um segundo estado para manter | Rascunho automático no navegador (`localStorage`) |
| DoR-9 | **Onde o código do bloco roda:** Local, no Python do servidor, sem pasta de projeto; caminhos relativos ficam relativos à pasta da tentativa, então os modelos orientam caminho completo. Docker: como hoje | É o comportamento do código `inline` desde a Sprint 0 | Pasta de projeto configurável por pipeline do construtor (contrato novo) |
| DoR-10 | **D-17:** a CLI mostra horários no fuso da máquina, com o deslocamento (ex.: `07/12 15:04 (-03:00)`), em `pipeorc runs`, `schedules list` e `run --watch` | Igual à interface | Manter UTC com o rótulo |
| DoR-11 | **Fixtures de equivalência (S3-12):** `tests/equivalence/fixtures/linear.py`, `fan_out_in.py` e `portao_wait_for.py`, cada uma com a mesma pipeline montada pelo construtor de teste (`tests/helpers/builder.py`) | Cumpre R4 (dados de teste identificados) | — |

## Modelos de código por tipo

Texto inicial de cada bloco ao sair da paleta. `nome` é o nome do bloco (DoR-2).

**`extract`**

```python
def nome():
    """Lê os dados da origem (arquivo, banco, API) e devolve o que os próximos blocos usam.
    Use caminhos completos, como C:/dados/vendas.csv."""
    dados = []
    return dados
```

**`test`** (portão)

```python
def nome(dados):
    """Portão: se uma verificação falhar, os blocos depois dele não rodam."""
    assert dados, "nenhum dado recebido"
```

**`transform`**

```python
def nome(dados):
    """Transforma os dados recebidos e devolve o resultado."""
    resultado = dados
    return resultado
```

**`load`**

```python
def nome(dados):
    """Grava os dados no destino (arquivo, banco, API).
    Devolva o que quiser ver no run, como o caminho gravado ou a quantidade de linhas."""
    return len(dados)
```

**`notify`**

```python
def nome():
    """Avisa que a pipeline terminou. Ligue por ordem (tracejado) ao bloco que precisa terminar antes."""
    print("pipeline concluída")
```

**`step`**

```python
def nome(entrada):
    """Passo genérico: recebe o que veio do bloco ligado e devolve o resultado."""
    return entrada
```

**`branch`** e **`wait`** (aviso "semântica na Sprint 4"; nesta sprint rodam uma vez, como passo comum)

```python
def nome(dados):
    """Escolhe o próximo bloco: a partir da Sprint 4, o nome devolvido decide qual ramo segue."""
    return "nome_do_bloco"
```

```python
def nome():
    """Espera uma condição: a partir da Sprint 4, é repetido até devolver True."""
    return True
```

**`container`**: sem código Python. Propriedades iniciais: imagem `alpine:3.20`, comando `echo "olá do contêiner"`.

Segredos no bloco: nas propriedades do bloco, um parâmetro com o valor `${secret:NOME}` (S3-05); a função recebe o valor nesse parâmetro, e ele é mascarado nos logs, como nas tags.

## Fora do escopo

Exportar pipeline de blocos como código com tags (Fase 2 posterior), colaboração, outras linguagens no bloco (Fase 2), `branch`/`wait` com semântica (Sprint 4).

## Roteiro de demonstração do gate (G3)

1. Criar do zero a pipeline "resumo_diario" com blocos extract → test → transform → load (Docker) → notify (ordem explícita).
2. Mostrar a validação impedindo salvar com um ciclo; corrigir.
3. Salvar, executar, acompanhar os blocos mudando de cor; abrir logs de um bloco.
4. Alterar o código de um bloco, salvar (versão 2), mostrar a diferença entre versões.
5. Abrir `etl_vendas` (vinda de tags) como blocos somente leitura; exportar YAML.
6. `scripts/check` com os testes de equivalência.

## Registro do gate

| Data | Decisão | Ressalvas |
|---|---|---|
| 2026-12-08 | **Aprovado com ressalva** pelo PO, depois da demonstração do roteiro G3 (2026-12-07) e dos ajustes que ela pediu (legibilidade do desenho, I-42 a I-44): S3-01 a S3-12 e S3-14 `Aceito`; itens herdados P-1, D-9, D-11, D-16, D-17 e D-22 atendidos | S3-13: a variante com a carga no Docker não rodou (Docker Desktop travado nesta máquina). Rodar `tests/e2e/test_builder_flow.py` com o Docker funcionando entra como item herdado da Sprint 4 |
