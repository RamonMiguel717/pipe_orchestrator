# Plugin de exemplo: o tipo `exemplo.sql`

Este pacote mostra como estender o pipeorc com um **tipo de ação** novo. O passo devolve uma consulta SQL;
o plugin executa a consulta num arquivo SQLite e entrega as linhas ao próximo passo.

## 1. O que um plugin tem

| Arquivo | Papel |
|---|---|
| `pyproject.toml` | Declara o entry point `"exemplo.sql" = "pipeorc_exemplo:sql"` no grupo `pipeorc.action_types` |
| `src/pipeorc_exemplo/__init__.py` | O objeto `sql`, que segue o contrato `pipeorc.plugins.ActionType` |
| `tests/test_contrato.py` | O teste de conformidade (`pipeorc.plugins.testing.check_action_type`) |
| `pipeline_vendas_sql.py` | Uma pipeline que usa o tipo novo como tag |

Grupos de entry points aceitos: `pipeorc.action_types`, `pipeorc.executors`, `pipeorc.connectors` e
`pipeorc.alerts`. Os contratos de cada grupo estão em `pipeorc/plugins/protocols.py`.

## 2. Regras do contrato

- **Nome com prefixo**, em minúsculas: `prefixo.nome` (aqui, `exemplo.sql`). O nome do entry point é o mesmo
  nome do objeto.
- **`requires_pipeorc`**: a faixa de versões do pipeorc que o plugin aceita, ex.: `">=0.5,<1"`. Se a versão
  instalada estiver fora da faixa, o servidor recusa o plugin e diz por quê.
- Tipo de ação: `label`, `description`, `icon`, `color` (`#rrggbb`) e `code_template`. No `code_template`,
  `{nome}` vira o nome do bloco no construtor.
- Ganchos opcionais:
  - `on_before_dispatch(ctx)`, no servidor, antes de cada tentativa;
  - `on_result(valor, ctx)`, no Python que executa o passo, para transformar o retorno da função.
    `ctx["params"]` traz os argumentos do passo.

## 3. Instalar

O plugin vai para o **mesmo Python do pipeorc**. Com pipx:

```powershell
pipx inject pipeorc .\exemplos\plugin-exemplo
```

Depois, reinicie o servidor (os plugins são lidos na partida) e confira:

```powershell
pipeorc doctor
```

A linha `Plugin exemplo.sql (tipo de ação, pipeorc-plugin-exemplo 0.1.0): carregado` confirma a carga. Um
plugin com erro também aparece ali e em **Sistema** na interface, com o motivo, e o servidor sobe do mesmo jeito.

## 4. Usar

**Como tag**, num arquivo de pipeline:

```python
from pipeorc import load, pipeline
from pipeorc.tags import exemplo


@exemplo.sql
def vendas_por_loja(banco: str):
    return "SELECT loja, SUM(total) AS total FROM vendas GROUP BY loja"
```

**No construtor**, o tipo "Consulta SQL" aparece na paleta com o ícone e a cor do plugin.

**No executor Docker**, o plugin precisa estar instalado dentro da imagem; sem ele, a tentativa falha com
uma mensagem que diz isso.

## 5. Testar o seu plugin

```powershell
python -m pytest exemplos\plugin-exemplo\tests
```

`check_action_type`, `check_executor`, `check_connector` e `check_alert_channel` levantam um erro com a lista
do que falta no objeto.
