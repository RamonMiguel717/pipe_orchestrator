# Sprint 4 — Retrospectiva e débitos (ciclo DevOps)

| Campo | Valor |
|---|---|
| Status | `Aprovado` — gate da Sprint 4 em 2026-12-08, com ressalva (D-23: variante Docker do S3-13) |
| Data | 2026-12-08 |
| Versão entregue | 0.5.0 (`pyproject.toml`, `pipeorc/__init__.py`, `web/package.json`) |

## 1. O que funcionou

- **DoR com 15 decisões fechadas antes de começar**, de novo. As perguntas que costumam parar uma sprint já estavam respondidas: forma de `branch` e `wait` na IR, junção depois de um ramo pulado, estado novo `WAITING`, onde fica o servidor SMTP e como o token do webhook é guardado.
- **IR aditiva sem mudar o hash.** Campo novo vazio fica fora do JSON canônico. Um teste guarda o hash de referência medido antes da sprint, e nenhuma pipeline registrada ganhou versão nova.
- **Pipelines de referência escritas antes da tela.** As fixtures `tests/fixtures/sprint4/` são montadas com tags e com blocos e rodam de ponta a ponta. Uma delas (`branch_juncao`) achou o C-25: um ramo não escolhido rodava quando também recebia dados de outro passo.
- **Ganchos de fim de run compartilhados.** Alertas e o gatilho "ao concluir outra pipeline" usam o mesmo gancho, chamado em todos os caminhos de término. O caminho do run não mudou.
- **O plugin de exemplo usa o teste de conformidade público.** O contrato foi testado do jeito que um autor de plugin vai usar, e isso achou o C-27 (mensagem errada para nome reservado).

## 2. O que não funcionou ou custou mais que o previsto

| Ponto | Efeito | Ajuste |
|---|---|---|
| Duas dependências previstas na DoR (`packaging`, `aiosmtpd`) | Acrescentá-las exigiria regenerar o lockfile pela rede | Subconjunto do PEP 440 próprio (I-45) e SMTP falso com a biblioteca padrão (I-46). Nenhuma dependência Python nova |
| Pipe fechado no Windows (D-1) | O Windows não dá `BrokenPipeError`: dá `OSError [Errno 22]`, que o typer repassa | Ponto de entrada novo `main` (I-53) e filtro pela origem do erro (I-54). Quem já instalou precisa reinstalar |
| `prettier` com `core.autocrlf` | A primeira conferência acusou 60 arquivos só por fim de linha | `endOfLine: "auto"` (I-57) |
| Heredoc do shell nos ajustes de código | `\n` dentro de textos Python virou quebra de linha real duas vezes, com erro de sintaxe | Edições de código pelo editor, nunca por heredoc |
| `/` passou a abrir a Visão geral | 9 testes antigos contavam com a lista de pipelines na raiz, com a versão antiga da interface ou com toda rota pedindo o token do servidor, e só caíram no `check` completo | Os testes de navegador abrem `/pipelines` por padrão. Lição: mudança de rota, de versão ou de autenticação pede uma busca nos testes antigos antes do `check` |
| Teste de paralelismo com limite de tempo total | Falhou em duas rodadas (10,4 s e 6,2 s contra 6 s); medido, o tempo total depende da carga da máquina e da cobertura, não do engine | O teste mede a demora de despacho entre passos (C-29), que é o que o engine controla |
| Demonstração com a suíte verde achou 5 problemas | O erro do passo não dizia a causa (só o código de saída), linhas ao vivo sem hora, parâmetro longo estourando a página, ramo pulado em vermelho e o receptor SMTP de teste com erro ao encerrar | Corrigidos antes do gate (C-30 a C-34), com testes. Lição repetida da Sprint 3: a demonstração com dados parecidos com os reais acha o que os testes não olham |
| Docker Desktop ainda travado | A variante Docker do S3-13 (D-23) e os testes Docker não rodaram de novo | Segue como pendência; ver seção 4 |

## 3. Propostas para o PO decidir

| # | Proposta | Por quê |
|---|---|---|
| P-3 | Antes do gate, reiniciar o Docker Desktop (ou a máquina) para rodar os testes Docker e a variante Docker do S3-13 | É a ressalva da Sprint 3; com a Sprint 5 empacotando o servidor em Docker, convém ter essa variante verde antes |

## 4. Débitos técnicos novos

| # | Débito | Impacto | Quando tratar |
|---|---|---|---|
| D-28 | Métricas calculadas na consulta; a Visão geral faz uma consulta por pipeline | Com dezenas de pipelines e muitos runs, a página fica mais lenta | Fase 2, ou na Sprint 5 se a medição de desempenho apontar |
| D-29 | O construtor não edita executores de plugin, só preserva | Quem usa executor de plugin precisa do código para mudá-lo | Fase 2 |
| D-30 | Token de webhook perdido não se recupera; é preciso recriar o gatilho | A URL muda e quem chama precisa ser atualizado | Aceito como está (mesmo modelo dos tokens de API) |
| D-31 | 3 `ResourceWarning` no fim da suíte (2 conexões SQLite e 1 transporte de subprocesso do asyncio fechados pelo coletor de lixo) | Nenhum no resultado; ruído na saída dos testes e possível conexão que fica aberta mais que o necessário | Sprint 5, junto com a revisão de desempenho |

## 5. Situação dos débitos anteriores

| # | Situação |
|---|---|
| D-1 (pipe fechado na CLI) | **Atendido** |
| D-2 (`logs --follow` de uma tarefa) | **Atendido** (sem passo, segue todos) |
| D-7 (CI em nuvem) | Aberto |
| D-10 (próxima tentativa de retry na API) | **Atendido** |
| D-12 (gatilho `schedule` no navegador) | Aceito como está |
| D-13 (segredos e tokens pela interface) | Proposto para a Sprint 5 |
| D-14 (relógio injetado no engine) | Aberto |
| D-15 (fuso `local` e horário de verão) | Documentado; revisar na Sprint 5 |
| D-18 (permissão da chave do cofre em Linux) | Aberto, com o CI (D-7) |
| D-19 (lockfiles só para Windows) | Aberto, com o CI (D-7) |
| D-20 (imagens baixadas ficam no Docker) | Aceito como está |
| D-21 (`doctor` sem a linha de contêineres com o Docker parado) | Aceito como está |
| D-23 (variante Docker do S3-13) | **Aberto**: Docker Desktop sem responder (P-3) |
| D-24 (pipeline chamada `new`) | **Atendido** |
| D-25 (campo desligado parecia ativo) | **Atendido** |
| D-26 (`prettier` fora do `check`) | **Atendido** |
| D-27 (token do servidor de teste nas mensagens) | **Atendido** |

## 6. Itens que vão para a próxima sprint

D-23 continua aberto até o Docker responder. A Sprint 5 depende da definição do ambiente de produção (A-4).
