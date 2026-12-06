# Sprint 1 — Relatório de testes

| Campo | Valor |
|---|---|
| Status | `Aprovado` — gate da Sprint 1 em 2026-12-06 |
| Data da execução | 2026-12-06 |
| Ambiente | Windows 10, Python 3.14.0 (`.venv`), Node 24, Chromium do Playwright; Docker Desktop com motor 29.10.1 (Linux) |
| Comando | `.\scripts\check.ps1` com o Docker ligado → código 0, "TUDO VERDE", cerca de 10,5 min (574 s de pytest). Sem Docker → código 0, "TUDO VERDE" |
| Versão | 0.3.0 |

## 1. Resultado por etapa do `check` (com Docker)

| Etapa | Resultado |
|---|---|
| ruff (formatação e lint) | 149 arquivos formatados; nenhum problema |
| mypy | sem erros em 75 arquivos |
| tsc (interface) | sem erros |
| vitest (interface) | 8 arquivos, 62 testes, todos passaram (eram 7 e 60 na Sprint 2) |
| build da interface | JS principal 296 kB (93 kB gzip) + grafo em pedaço separado 239 kB (79 kB gzip) |
| pytest | **286 testes: 285 passaram, 1 pulado no Windows** (eram 223 na Sprint 2) |
| pisos de cobertura (DoD D3) | todos atendidos |

## 2. Testes Python por tipo

| Tipo | Arquivos | Testes | Novos nesta sprint | O que a sprint acrescentou |
|---|---|---|---|---|
| Unitários | 18 | 141 | +19 | Executor Docker com cliente falso: montagens, variáveis, rótulos, limites, download com progresso e com falha, criação que estoura o tempo, estouro de memória, contêiner mantido em falha, cache da saúde, horário das linhas, regra de contêiner esquecido, configuração `[executor.docker]` |
| Integração (servidor real em uvicorn) | 18 | 87 | +16 | Contrato comum aos executores (6 testes × Local e Docker), run com executor indisponível, `/info` com o motivo |
| Docker real (marcador `docker`) | 11 | 25 | +25 | Ver a tabela abaixo; 24 usam o Docker e 1 (`--watch` do download) não |
| Equivalência tags ≡ blocos | 1 | 2 | — | — |
| Ponta a ponta (Playwright + Chromium) | 8 | 31 | +3 | Indicador do Docker pronto e parado, com o motivo; progresso do download na página do run |

Testes que precisam do Docker: 24 em `tests/docker/`, 6 do contrato em `tests/integration/test_executor_contract.py` e 2 de navegador em `tests/e2e/test_docker_ui.py` — **32 no total**. Um teste unitário (permissão `600` da chave do cofre) só roda em Linux e macOS; no Windows aparece como pulado.

| Arquivo em `tests/docker/` | Critério | O que verifica com Docker real |
|---|---|---|
| `test_docker_executor.py` | S1-02 | Passo inline em contêiner; pipeline Local → Docker → Local com artefato atravessando |
| `test_plain_image.py` | S1-03 | Runner em `python:3.12-slim` sem nada do produto |
| `test_pull.py` | S1-04 | Imagem ausente baixada com progresso; falha de download com mensagem; eventos no SSE e no `--watch` |
| `test_logs_stream.py` | S1-05 | Primeira linha antes do fim; 1 s entre linhas escritas com 1 s de intervalo |
| `test_env.py` | S1-06, S2-12 | `env` da IR e segredos chegam; ambiente do servidor não; segredo mascarado e fora dos arquivos e da API |
| `test_timeout_cleanup.py` | S1-07 | Tempo limite mata e remove; sucesso e falha removem; `keep_failed_containers` mantém |
| `test_limits.py` | S1-08, S0-31 | Memória, troca e CPU no `inspect`; padrões; estouro de 128 MB falha o passo e o servidor segue |
| `test_labels.py` | S1-09 | Rótulos durante o passo; `doctor` lista e limpa os esquecidos |
| `test_container_type.py` | S1-10 | Texto com `sh -c`, lista direta, código de saída, tag `@container` de ponta a ponta |
| `test_paths_windows.py` | S1-13 | Pasta com espaços e acentos; caminho absoluto do Windows traduzido |
| `test_example.py` | DoR-4 | `exemplos/etl_docker.py` registrado e executado com sucesso |

## 3. Cobertura (linhas)

| Grupo | Cobertura | Piso | Sprint 2 |
|---|---|---|---|
| `pipeorc/ir` | 98,8 % | 80 % | 98,8 % |
| `pipeorc/sdk` | 93,9 % | 80 % | 93,7 % |
| `pipeorc/runner` | 94,4 % | 80 % | 89,4 % |
| `pipeorc/server/engine` | 88,6 % | 80 % | 88,6 % |
| restante do pacote | 92,1 % | 60 % | 92,2 % |
| **Total** | **92 %** | — | 92 % |

O código que roda em subprocesso passou a ser medido (D-6). O executor Docker (`pipeorc/server/executors/docker.py`) tem 93 % com o Docker ligado. Sem Docker, o total cai para 90 % e todos os pisos continuam atendidos.

## 4. `check` sem Docker (S1-14)

| Rodada | Resultado |
|---|---|
| `PIPEORC_TEST_DOCKER=off` (Docker ligado, testes forçados a pular) | "TUDO VERDE", 402 s de pytest: 249 passaram e 33 pulados — os 32 de Docker com o motivo "testes docker desligados por PIPEORC_TEST_DOCKER=off" e o da chave do cofre |
| Docker Desktop realmente parado (`docker desktop stop`), testes de Docker e de executores | 11 passaram e 30 pulados, cada um com o motivo "Docker indisponível (not_running): Docker Desktop está instalado mas não está em execução. Abra-o e tente de novo." |

## 5. Demonstração (roteiro G1)

Servidor em diretório isolado (`PIPEORC_HOME` temporário, porta 8799), com `exemplos/etl_docker.py` e o segredo `DB_URL`. As imagens `python:3.12-slim` e `alpine:3.20` foram removidas antes, para mostrar o download ao vivo.

| Item | Resultado |
|---|---|
| 1. `pipeorc doctor` | Linha `docker`: "Docker disponível (servidor 29.10.1, linux)"; linha `containers`: "Nenhum contêiner esquecido pelo pipeorc" |
| 2. `etl_docker` com download ao vivo | Primeira rodada: o `run --watch` mostrou o progresso, mas repetia o início e o fim do download (C-11). Depois da correção, nova rodada com a imagem removida: "Baixando a imagem python:3.12-slim...", "baixando a imagem python:3.12-slim: 23%", 40%, 50%… 100%, "Imagem python:3.12-slim baixada em 20,7 s.", sem linhas repetidas. Log do passo `carregar` na primeira rodada: "Baixando a imagem python:3.12-slim...", "Imagem python:3.12-slim baixada em 38,5 s.", "Iniciando o contêiner pipeorc-5d99c8f4-carregar-1-9647", "rodando no contêiner: Python 3.12.16 (Linux)", "conectando em ***", três lotes. Run em SUCCESS em 51,5 s; o segundo run, com as imagens já presentes, em 5,3 s |
| 3. `docker ps` durante e depois | Durante: o contêiner do passo com `run=` e `task=` nos rótulos. Depois: 0 contêineres do pipeorc |
| 4. Docker Desktop parado | `doctor`: `warn`, "Docker Desktop está instalado mas não está em execução. Abra-o e tente de novo." Run de `etl_docker`: `FAILED` em 0,1 s, os 5 passos `SKIPPED` sem iniciar, com a mesma frase. `etl_vendas` (só Local) rodou em SUCCESS com o Docker parado. Interface: "Docker parado" em âmbar no cabeçalho; um clique mostra a frase; a página do run mostra o erro em destaque |
| 5. Passo `container` | `arquivar` em `alpine:3.20`: "arquivando o resumo", o conteúdo de `/work/inputs.json` e a data do contêiner; `alpine:3.20` baixada em 6,6 s |
| 6. `check` com os testes Docker | Seção 1 |

Inspeção visual na interface (navegador embutido): lista de runs, página do run com os 5 passos e os tipos (Extração, Teste, Passo, Carga, Contêiner), logs de `carregar` e `arquivar` com horários, indicador do Docker pronto, parado e de volta a pronto depois de religar.

## 6. Defeitos encontrados e corrigidos durante a sprint

Detalhes na [nota de implementação](../04-desenvolvimento/sprint-1.md), seção 3.

| # | Defeito | Como foi achado |
|---|---|---|
| C-6 | `doctor` não achava o Docker Desktop instalado por usuário | Diagnóstico na máquina do PO |
| C-7 | Mensagem antiga ("SDK chega na Sprint 1") sem o pacote do Docker | Revisão do `doctor` |
| C-8 | Testes Docker pulados com o Docker Desktop "dormindo" (5 s de espera) | Primeira rodada do `check` |
| C-9 | Criação que estoura o tempo deixava o contêiner no Docker | `check` com Docker lento |
| C-10 | README sem a Sprint 2 aprovada | Revisão dos documentos |
| C-11 | `run --watch` repetia o início e o fim do download | Demonstração |
| C-12 | Linhas escritas com 1 s de intervalo apareciam com 0,54 s quando chegavam juntas | Inspeção visual dos logs de `carregar` |
| C-13 | "Event loop is closed" ao encerrar o servidor com passo Docker rodando | Log do servidor nos testes |

Ajustes só nos testes: um teste de rótulos contava contêineres de rodadas anteriores (passou a usar o rótulo da instalação e ids únicos); um teste lia a saída do `docker` com a codificação do Windows (cp1252); o teste da Sprint 0 que esperava "Docker não configurado" passou a remover o executor Docker do servidor de teste.

## 7. Avisos conhecidos que não afetam o resultado

- `PytestRemovedIn10Warning` vindo do próprio plugin `pytest-playwright` (o mesmo das sprints anteriores).
- O aviso do asyncio no Windows (D-8) não apareceu em nenhuma execução desta sprint.

## 8. Não coberto nesta sprint

- Linux: a suíte rodou só no Windows (D-7, D-18, D-19).
- Docker Desktop em economia de recursos durante um passo: coberto pelo tempo de espera maior (I-30) e pelo teste de criação que estoura o tempo com cliente falso; não há teste com o Docker real entrando em economia no meio da execução.
