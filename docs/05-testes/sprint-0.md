# Sprint 0 — Relatório de testes

| Campo | Valor |
|---|---|
| Status | `Aprovado` — gate da Sprint 0 em 2026-11-25 |
| Data da execução | 2026-11-25 |
| Ambiente | Windows 10, Python 3.14.0 (`.venv`), Node 24, Chromium do Playwright; Docker **ausente** |
| Comando | `.\scripts\check.ps1` → código 0, "TUDO VERDE", 205 s |

## 1. Resultado por etapa do `check`

| Etapa | Resultado |
|---|---|
| ruff (formatação e lint) | 101 arquivos formatados; nenhum problema |
| mypy | sem erros em 61 arquivos |
| tsc (interface) | sem erros |
| vitest (interface) | 3 arquivos, 25 testes, todos passaram |
| build da interface | `index.html` + JS principal 264 kB (84 kB gzip) + grafo em pedaço separado 238 kB (79 kB gzip) |
| pytest | **162 testes, todos passaram** |
| pisos de cobertura (DoD D3) | todos atendidos |

## 2. Testes Python por tipo

| Tipo | Arquivos | Testes | O que cobrem |
|---|---|---|---|
| Unitários | 15 | 90 | IR, tags, inferência, erros, descoberta, runner, banco, fronteiras |
| Integração (servidor real em uvicorn) | 9 | 45 | API, SSE, engine, executor Local, CLI, init, registro em subprocesso |
| Equivalência tags ≡ blocos | 1 | 2 | Mesma IR pelos dois caminhos |
| Ponta a ponta (Playwright + Chromium) | 4 | 16 | Interface: conexão, lista, grafo, run com logs |
| Docker | 0 | 0 | Sprint 1 |

## 3. Cobertura (linhas)

| Grupo | Cobertura | Piso |
|---|---|---|
| `pipeorc/ir` | 98,8 % | 80 % |
| `pipeorc/sdk` | 93,4 % | 80 % |
| `pipeorc/runner` | 93,3 % | 80 % |
| `pipeorc/server/engine` | 92,0 % | 80 % |
| restante do pacote | 90,4 % | 60 % |
| **Total** | **92 %** | — |

O código executado em subprocesso (`python -m pipeorc.runner`, `python -m pipeorc.sdk.discovery`, `python -m pipeorc.server`) não entra na medição, então os números reais são um pouco maiores (débito D-6).

## 4. Verificações manuais

| Verificação | Resultado |
|---|---|
| Roteiro G0, passos 1 a 4 e 6, pela CLI real em diretório temporário | `init`, `server start --detach`, `doctor`, `register`, `show`, `run --watch` em SUCCESS em 2,5 s; pipeline com teste falhando → teste FAILED e carga SKIPPED |
| Instalação isolada com pipx (S0-04) | 49 s; ambiente de 66 MB; wheel de 243 KB com a interface; `pipeorc --version` e run de exemplo funcionando pelo pacote instalado |
| Interface no navegador (roteiro G0, passo 5) | Lista de pipelines, grafo, detalhe de run com falha e logs conferidos visualmente |

## 5. Defeitos encontrados e corrigidos durante a sprint

| # | Defeito | Como foi achado | Correção |
|---|---|---|---|
| T-1 | Fechamento do fluxo SSE gerava erro "generator already running" | Teste de integração com servidor real | Encerramento seguro do gerador |
| T-2 | `POST /runs` podia responder já com o run em andamento, estado não determinístico | Teste de integração | Resposta montada antes do despacho |
| T-3 | CLI interpretava `[tarefa]` como marcação de estilo e apagava o nome | Teste da CLI | Escape do texto |
| T-4 | `--watch` perdia as primeiras transições | Demonstração manual | Replay com `Last-Event-ID: 0` |
| T-5 | Gatilho dos runs sempre "API", mesmo disparados pela interface ou CLI | Relatório da interface | Campo `trigger` (`manual` ou `api`) |
| T-6 | Interface só aparecia após reiniciar o servidor depois do primeiro build | Relatório da interface | Arquivos estáticos resolvidos a cada requisição, com proteção contra acesso fora da pasta |
| T-7 | Grafo punha `extrair_clientes` na segunda coluna e uma aresta passava por trás de outro cartão | Inspeção visual | Origens ancoradas na primeira coluna; teste de layout |
| T-8 | Traceback da tarefa começava com quadros internos do runner | Inspeção visual do log | Quadros do runner e do decorator removidos; teste |
| T-9 | Testes assíncronos falhavam quando rodavam depois dos testes de navegador | `check` completo | Testes de ponta a ponta ordenados por último |
| T-10 | `check.ps1` abortava por aviso em stderr no Windows PowerShell 5.1 | `check` completo | Sucesso decidido só pelo código de saída |

## 6. Avisos conhecidos que não afetam o resultado

- `PytestUnraisableExceptionWarning` do asyncio no Windows ao coletar transportes de subprocesso já encerrados (testes do executor Local). Cosmético; registrado como D-8.
- `PytestRemovedIn10Warning` vindo do próprio plugin `pytest-playwright`.

## 7. Não coberto nesta sprint

- Execução em Docker (Sprint 1; Docker ausente nesta máquina).
- Consumo de memória por tarefa (ressalva em S0-31).
- Linux: a suíte foi executada só no Windows. O `scripts/check.sh` existe, mas não rodou em Linux.
