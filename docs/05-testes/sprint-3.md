# Sprint 3 — Relatório de testes

| Campo | Valor |
|---|---|
| Status | `Aprovado` — gate da Sprint 3 em 2026-12-08, com ressalva no S3-13 (variante Docker) |
| Data da execução | 2026-12-08 (depois dos ajustes da demonstração) |
| Ambiente | Windows 11, Python 3.14 (`.venv`), Node 24, Microsoft Edge via Playwright (`--browser-channel msedge`); Docker Desktop **travado**, testes Docker desligados (`PIPEORC_TEST_DOCKER=off`) |
| Comando | `scripts/check.sh` → código 0, "TUDO VERDE"; pytest em 436 s |
| Versão | 0.3.0 (sem troca de versão até o gate) |

## 1. Resultado por etapa do `check`

| Etapa | Resultado |
|---|---|
| ruff (formatação e lint) | 181 arquivos formatados; nenhum problema |
| mypy | sem erros em 79 arquivos |
| tsc (interface) | sem erros |
| vitest (interface) | 13 arquivos, **114 testes**, todos passaram (eram 62 na Sprint 1) |
| build da interface | JS principal 334 kB (102 kB gzip); editor Monaco em pedaço separado 2.847 kB (736 kB gzip) + 101 kB de CSS, baixado só no construtor (DoR-1) |
| pytest | **401 testes: 367 passaram, 34 pulados** (33 pedem Docker; 1 só vale fora do Windows) |
| pisos de cobertura (DoD D3) | todos atendidos; **93 %** no total |

## 2. Testes Python por tipo

| Tipo | Arquivos | Testes | O que a sprint acrescentou |
|---|---|---|---|
| Unitários | 21 | 168 | Horário local na CLI (D-17), compartilhamento de pastas no `doctor` (D-22) |
| Integração (servidor real em uvicorn) | 24 | 127 | `:validate` (S3-07), erros de código inline e limites (S3-11), salvar do construtor, versões, diferença entre versões e código de uma versão (S3-08, S3-10), P-1 |
| Equivalência tags ≡ blocos | 2 | 6 | Três pipelines de referência (S3-12) |
| Docker (`tests/docker`) | 11 | 25 | — (todos pulados nesta execução) |
| Ponta a ponta (Playwright) | 22 | 75 | 31 testes do construtor em 11 arquivos novos (abaixo) e reconexão depois de reiniciar o servidor (D-11) |

### Testes do construtor por critério

| Critério | Arquivo | Testes | Resultado |
|---|---|---|---|
| S3-01 | `tests/e2e/test_builder_palette.py` | 10 | passaram |
| S3-02, DoR-8 | `tests/e2e/test_builder_crud.py` | 3 | passaram |
| S3-03, S3-11 | `tests/e2e/test_builder_editor.py` | 3 | passaram |
| S3-04 | `tests/e2e/test_builder_edges.py` | 3 | passaram |
| S3-05 | `tests/e2e/test_builder_props.py` | 2 | passaram |
| S3-06 | `web/tests/builderValidation.test.ts` | 19 | passaram |
| S3-07 | `tests/integration/test_validate_endpoint.py` | 4 | passaram |
| S3-08 | `tests/integration/test_builder_save.py`, `tests/e2e/test_versions.py` | 4 + 1 | passaram |
| S3-09 | `tests/e2e/test_builder_run.py` | 2 | passaram |
| S3-10 | `tests/e2e/test_tags_readonly.py` | 2 | passaram |
| S3-11 | `tests/integration/test_inline_errors.py` | 4 | passaram |
| S3-12 | `tests/equivalence/test_fixtures.py`, `web/tests/builderEquivalence.test.ts` | 6 + 3 | passaram |
| S3-13 | `tests/e2e/test_builder_flow.py` | 2 | variante Local passou; variante Docker **pulada** |
| S3-14 | `tests/e2e/test_builder_keyboard.py`, `web/tests/typeContrast.test.ts` | 1 + 19 | passaram |
| Legibilidade (demonstração do gate) | `tests/e2e/test_builder_canvas.py` | 2 | passaram |

## 3. Cobertura (linhas)

| Grupo | Cobertura | Piso |
|---|---|---|
| `pipeorc/ir` | 96,5 % | 80 % |
| `pipeorc/sdk` | 94,0 % | 80 % |
| `pipeorc/runner` | 94,4 % | 80 % |
| `pipeorc/server/engine` | 88,9 % | 80 % |
| outros | 92,5 % | 60 % |
| **Total** | **93 %** | — |

Sem Docker os módulos do executor Docker ficam menos cobertos; os pisos foram atendidos mesmo assim.

## 4. Acessibilidade (S3-14) — lista de verificação

| Item | Como foi verificado | Resultado |
|---|---|---|
| Adicionar bloco pelo teclado (Enter e Espaço na paleta) | `test_builder_keyboard.py`, `test_builder_crud.py` | OK |
| Selecionar bloco no desenho (foco + Enter) e pela lista "Bloco selecionado" | `test_builder_keyboard.py` | OK |
| Ligar sem arrastar (origem de cada parâmetro nas propriedades, mudada com as setas) | `test_builder_keyboard.py` | OK |
| Salvar (Ctrl+S, também com foco num campo), desfazer/refazer (Ctrl+Z, Ctrl+Y, Ctrl+Shift+Z) | `test_builder_keyboard.py`, `test_builder_crud.py` | OK |
| Remover com confirmação pelo teclado | `test_builder_keyboard.py` | OK |
| Tab sai dos campos sem prender o foco | `test_builder_keyboard.py` | OK |
| Nós, ligações e controles com nomes em português para leitor de tela | `test_builder_keyboard.py`, `test_builder_edges.py` | OK depois da correção C-20 |
| Contraste: texto de cada tipo sobre o fundo claro e sobre branco ≥ 4,5:1 | `typeContrast.test.ts` | OK |
| Contraste: ícone branco sobre a cor do tipo e borda colorida sobre o fundo da paleta ≥ 3:1 | `typeContrast.test.ts` | OK depois da correção C-21 (o tipo `test` dava 2,9:1) |
| Selos do construtor (portão, problema, estados do run) ≥ 4,5:1 | `typeContrast.test.ts` | OK |

## 5. Defeitos encontrados e corrigidos durante a sprint

Os defeitos C-14 a C-24 estão na [nota de implementação](../04-desenvolvimento/sprint-3.md#3-defeitos-corrigidos-de-passagem). Também ajustados nos próprios testes:

- O teste de layout com 40 grafos aleatórios (D-9) leva ~2 s sozinho e passou de 5 s com os 13 arquivos rodando em paralelo no `check`. Ganhou limite próprio de 30 s.
- O arraste nos testes do construtor esperava o desenho terminar de se reenquadrar antes de soltar (`settle` em `tests/e2e/builder_helpers.py`); sem isso, um arraste feito logo depois de adicionar um bloco podia cair fora da porta.
- Para escrever no Monaco, os testes colam o texto (evento de colar), porque digitar dispara a indentação automática do editor e muda o código.

## 6. Demonstração (roteiro G3), 2026-12-07

Rodada a pedido do PO num Edge visível e num servidor de teste isolado, passo a passo: montar `resumo_diario` (extração → teste → transformação → carga → notificação com ordem explícita), validação impedindo salvar, executar com as cores ao vivo e o log, versão 2 com a diferença, `etl_vendas` como blocos somente leitura e exportação YAML. Todos os passos funcionaram; a carga rodou Local (Docker travado).

A demonstração mostrou que, com 5 blocos em linha, o desenho encolhia até o texto ficar ilegível (C-23). Corrigido com I-42 e I-43; a nova rodada de testes também achou o C-22 e o C-24.

## 7. Avisos conhecidos que não afetam o resultado

- 4 avisos do pytest: `PytestRemovedIn10Warning` vindo do plugin do Playwright (fixture `base_url`), já presente nas sprints anteriores.

## 8. Não coberto nesta execução

- **Testes Docker (33 pulados), incluindo a variante Docker do S3-13** (`test_three_blocks_end_to_end_with_load_in_docker`). O Docker Desktop desta máquina está travado; o check rodou com `PIPEORC_TEST_DOCKER=off`. Recomendado rodar `scripts/check.sh` com o Docker funcionando antes de aprovar o gate, ou aprovar o S3-13 com ressalva.
- O passo 3 do roteiro G3 (carga no Docker) rodou com a carga Local.
