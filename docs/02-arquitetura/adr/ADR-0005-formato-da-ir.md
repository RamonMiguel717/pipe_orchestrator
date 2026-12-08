# ADR-0005 — Formato e versionamento da IR

| Status | Data | Decisores |
|---|---|---|
| `Aceito` — Gate 2 em 2026-11-22 | 2026-11-22 | Agente, sustentado pelo spike C |

## Contexto

A Definição de pipeline (IR) é o ponto de convergência entre tags e blocos e o que o servidor armazena e executa. O spike C validou um esquema v0.1 e a equivalência entre os dois caminhos.

## Opções consideradas

| Aspecto | Opções | Escolha |
|---|---|---|
| Formato canônico | JSON; YAML; formato binário | **JSON** (API, banco); YAML só import/export |
| Fonte do schema | schema escrito à mão; **gerado dos modelos Pydantic** | gerado (uma fonte de verdade) |
| Arestas | lista separada de `edges`; **derivadas de `inputs` + `after`** | derivadas (sem redundância que dessincroniza) |
| Versionamento | mutável; **versões imutáveis por hash** | imutáveis |

## Decisão

### Estrutura (v0.1, evolui com `ir_version`)

```json
{
  "ir_version": "0.1",
  "pipeline": {
    "name": "etl_vendas", "description": "...", "version": null,
    "schedule": {"cron": "0 6 * * *"},
    "source": {"kind": "tags" | "builder", "module": "...", "path": "..."}
  },
  "tasks": [{
    "id": "carregar", "type": "load",
    "inputs": {"transformar": "transformar"},
    "after": ["validar"],
    "retries": 0, "timeout_s": null, "params": {},
    "executor": {"kind": "local"} | {"kind": "docker", "image": "...", "env": {...}},
    "code": {"kind": "module", "language": "python", "module": "etl", "callable": "carregar", "path": "etl.py"}
          | {"kind": "inline", "language": "python", "source": "...", "entrypoint": "carregar"}
  }]
}
```

### Regras

1. **JSON canônico** (chaves ordenadas, tarefas ordenadas por `id`) é o que a API recebe/devolve e o banco guarda. O **hash SHA-256** do JSON canônico identifica a versão.
2. **Registrar uma IR** cuja hash já existe para aquela pipeline não cria versão nova. Hash diferente cria `PipelineVersion` nova e imutável; runs referenciam a versão.
3. O JSON Schema é **gerado** dos modelos Pydantic (`pipeorc ir schema`) e publicado com a API para validação por terceiros.
4. **YAML** é aceito em `pipeorc import` / produzido em `pipeorc export` e no botão de exportar da interface; convertido para JSON canônico na entrada.
5. Referências a segredos em `executor.env` e `params` usam `${secret:NOME}` e são resolvidas só no despacho (ADR-0009); a IR nunca contém o valor.
6. Mudanças incompatíveis incrementam `ir_version`; o servidor mantém migradores de IR entre versões.

## Consequências

- Positivas: equivalência tags ≡ blocos garantida por construção; histórico de versões gratuito; validação uniforme em SDK, servidor e interface (schema).
- Negativas: `inline` guarda código no banco (ok para blocos; limitar tamanho); `module` depende de o arquivo existir na execução.
- Riscos: crescimento do schema; mitigado por `ir_version` e testes de compatibilidade.

## Relacionados

ADR-0003, ADR-0004, ADR-0009; spike C; bloco B02.

## Emenda 1 — parâmetros da pipeline (Sprint 0) — `Aceita` no gate da Sprint 0 (2026-11-25)

**Contexto.** O critério aprovado S0-15 exige que os parâmetros da função `@pipeline` (com valor padrão) virem parâmetros da pipeline e possam ser sobrescritos por `pipeorc run --param`. A estrutura original deste ADR não tinha onde guardá-los.

**Mudança aditiva, dentro da v0.1** (nenhuma IR existente fica inválida):

- `pipeline.params`: objeto `{nome: valor padrão}`; padrão `{}`.
- Em `tasks[].params`, o valor `"${param:nome}"` referencia um parâmetro da pipeline. O Engine resolve no despacho com a precedência: valor do run > padrão da pipeline. Referência a parâmetro inexistente falha a tentativa com mensagem clara.
- `POST /runs` rejeita parâmetros que a pipeline não declara (422, lista os aceitos).
- `tasks[].code` passa a ser opcional apenas para `type = "container"` (já previsto no ADR-0004), e obrigatório nos demais tipos.

**Consequência.** O construtor de blocos (Sprint 3) usa a mesma convenção. `${secret:nome}` continua reservado para a Sprint 2 e hoje falha com mensagem explícita.

## Emenda 2 — `wait`, `branch` e tipos de plugin (Sprint 4) — `Aceita` com a DoR da Sprint 4 (2026-12-08)

**Contexto.** A Sprint 4 dá semântica a `branch` e `wait` (S4-08, S4-09) e aceita tipos de ação e executores de plugin (S4-04, S4-06). Os dois casos precisam de configuração na IR. Ver as decisões DoR-1 a DoR-4 e DoR-8 em `docs/03-criterios-aceite/sprint-4.md`.

**Mudança aditiva, dentro da v0.1** (nenhuma IR existente fica inválida):

- `tasks[].wait`: `{interval_s: int >= 1, max_wait_s: int >= interval_s}`, só para `type = "wait"`; padrão 60 e 3600. Ausente = padrão.
- `tasks[].branch`: `{on_true: [ids], on_false: [ids]}`, só para `type = "branch"`, usado quando o passo devolve um booleano. Os ids têm de ser dependentes diretos do passo.
- `tasks[].type`: além dos 9 tipos do núcleo, aceita `prefixo.nome` (letras minúsculas, números e `_`), que é um tipo de plugin. O registro recusa um tipo que não está instalado.
- `executor`: além de `local` e `docker`, aceita `{kind: "prefixo.nome", config: {...}}`, que é um executor de plugin.
- **JSON canônico:** um campo opcional que esta emenda introduz e que está vazio (`wait`, `branch`, `config`) **não entra** no JSON canônico. Assim o hash das pipelines registradas antes da emenda não muda, e registrar de novo o mesmo código não cria versão nova.

**Consequência.** O SDK (`@wait(interval=…, max_wait=…)`, `@branch(on_true=…, on_false=…)`, `from pipeorc.tags import <prefixo>`) e o construtor geram os mesmos campos, e o teste de equivalência tags ≡ blocos cobre os dois.
