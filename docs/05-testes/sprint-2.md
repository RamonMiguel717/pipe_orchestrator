# Sprint 2 — Relatório de testes

| Campo | Valor |
|---|---|
| Status | `Aprovado` — gate da Sprint 2 em 2026-11-30 |
| Data da execução | 2026-11-30 |
| Ambiente | Windows 10, Python 3.14.0 (`.venv`), Node 24, Chromium do Playwright; Docker **ausente** |
| Comando | `.\scripts\check.ps1` → código 0, "TUDO VERDE", 271 s |
| Versão | 0.2.0 |

## 1. Resultado por etapa do `check`

| Etapa | Resultado |
|---|---|
| ruff (formatação e lint) | 128 arquivos formatados; nenhum problema |
| mypy | sem erros em 74 arquivos |
| tsc (interface) | sem erros |
| vitest (interface) | 7 arquivos, 60 testes, todos passaram (eram 3 e 25 na Sprint 0) |
| build da interface | JS principal 294 kB (92 kB gzip) + grafo em pedaço separado 239 kB (79 kB gzip) |
| pytest | **223 testes: 222 passaram, 1 pulado no Windows** (eram 162 na Sprint 0) |
| pisos de cobertura (DoD D3) | todos atendidos |

## 2. Testes Python por tipo

| Tipo | Arquivos | Testes | Novos nesta sprint | O que a sprint acrescentou |
|---|---|---|---|---|
| Unitários | 17 | 122 | +32 | Cron e fusos, laço do agendador com relógio simulado (políticas de perdidos e sobreposição), cofre, resolução e mascaramento de segredos, aviso de descoberta para `secret()` |
| Integração (servidor real em uvicorn) | 15 | 71 | +26 | Cancelamento, limites por pipeline e globais, tempos limite, retries, recuperação após queda, segredos, tokens (todas as rotas), agendamentos pela API, histórico e poda, comandos novos da CLI |
| Equivalência tags ≡ blocos | 1 | 2 | — | — |
| Ponta a ponta (Playwright + Chromium) | 7 | 28 | +12 | Formulário de agendamento com prévia, cron inválido, habilitar/editar/excluir, origem "código", runs simultâneos, filtro de período e de estado, cancelar em execução e na fila, tentativas e espera de retry ao vivo |
| Docker | 0 | 0 | — | Sprint 1 |

Um teste unitário (permissão `600` da chave do cofre) só roda em Linux e macOS; no Windows aparece como pulado.

## 3. Cobertura (linhas)

| Grupo | Cobertura | Piso | Sprint 0 |
|---|---|---|---|
| `pipeorc/ir` | 98,8 % | 80 % | 98,8 % |
| `pipeorc/sdk` | 93,7 % | 80 % | 93,4 % |
| `pipeorc/runner` | 89,4 % | 80 % | 93,3 % |
| `pipeorc/server/engine` | 88,6 % | 80 % | 92,0 % |
| restante do pacote | 92,2 % | 60 % | 90,4 % |
| **Total** | **92 %** | — | 92 % |

Como na Sprint 0, o código que roda em subprocesso (runner, descoberta, servidor iniciado pela CLI) não entra na medição (débito D-6). A queda do runner (de 93,3 % para 89,4 %) vem das linhas novas de segredo, exercitadas só pelo subprocesso.

## 4. Verificações manuais

Servidor de demonstração em diretório isolado (`PIPEORC_HOME` temporário, porta 8799), com `exemplos/etl_vendas.py` e duas pipelines de demonstração: `com_retry` (uma etapa falha duas vezes; usa o segredo `DB_SENHA`; cron `*/5 * * * *` no código) e `demorada` (60 s de trabalho).

| Verificação | Resultado |
|---|---|
| Fluxo pela CLI: `init`, `server start --detach`, `secrets set`, `register`, `run --watch` | `com_retry` em SUCCESS na 3ª tentativa, com `RETRY_WAIT` entre elas; log `gravando total=6 com a senha ***`. O registro mostrou o próximo disparo do agendamento vindo do código |
| Fila por pipeline (limite 1) e cancelamento pela CLI | 3 runs de `demorada`: 1 em execução e 2 `PENDING`; `pipeorc runs cancel` no 3º → "cancelado (estava na fila)" |
| Disparo real pelo agendador (S2-03) | Cron `*/5` disparou às 15:55:14 (tique de 15 s), gatilho `schedule`, SUCCESS; `last_fire_at` e `next_fire_at` atualizados |
| Política `run_once` com o servidor desligado (S2-04, roteiro G2 passo 2) | **Sem disparo no horário** (cron `*/2`, desligado das 16:14:23 às 16:17:35; perdeu o das 16:16): evento `missed: 1, policy: run_once, recovered: 1` e **um run de recuperação** criado 1 s depois de religar, SUCCESS. **Com disparo no horário** (cron `* * * * *`, desligado das 16:01:29 às 16:04:54): `missed: 2, recovered: 0` e um único run, o do disparo das 16:04, que já conta como o "run único" (decisão I-18) |
| Política `skip` com o servidor desligado (S2-04) | Cron `* * * * *`; desligado das 16:06:56 às 16:10:23. Evento `schedule.missed` com `missed: 3, policy: skip, recovered: 0`; só o disparo das 16:10, que estava no horário, virou run |
| Interface: lista de pipelines | Coluna "Agendamento" no horário local ("hoje às 15:55", "amanhã às 06:00") |
| Interface: detalhe da pipeline | Próximo disparo "em 1 min"; runs simultâneos; grafo com `senha=${secret:DB_SENHA}` (só a referência); cartão de agendamentos com origem, fuso, próximos disparos, políticas e contadores |
| Interface: novo agendamento | Cron inválido → mensagem em pt-BR e botão bloqueado; atalho "dias úteis às 08:00" → prévia ter/qua/qui 08:00 (30/11/2026 é segunda); criado com `America/Sao_Paulo` e "Executar uma vez" |
| Interface: cancelar run em execução | Diálogo de confirmação; run `Cancelado` antes da tela seguinte (menos de 3 s), motivo "cancelado a pedido", passo seguinte cancelado sem iniciar, botão some |
| Interface: tentativas | Etiquetas "1 · Falhou", "2 · Falhou", "3 · Sucesso" com duração; cada uma abre o próprio log |
| Interface: histórico | Filtro por pipeline mostra o run de gatilho "agendamento"; período até ontem → "Nenhum run encontrado"; filtros guardados na URL |

## 5. Defeitos encontrados e corrigidos durante a sprint

| # | Defeito | Como foi achado | Correção |
|---|---|---|---|
| T-1 | O runner aproveitava `PIPEORC_WORKDIR`/`TASK_ID`/`ARTIFACTS` herdados do ambiente; a tarefa enxergava o diretório de outra tentativa | `check` completo: teste de navegador do retry falhava só depois dos testes do runner | Runner sempre sobrescreve; testes do runner isolam o ambiente; teste de regressão no executor |
| T-2 | Agendamento da definição duplicado quando criado e sincronizado na mesma sessão | Teste de integração | Agendamento anexado à coleção da pipeline |
| T-3 | Encerramento normal e queda registravam o mesmo motivo, e o encerramento deixava processos vivos | Teste de recuperação com servidor real | Encerramento mata as tentativas e registra "encerrado"; queda vira "reiniciado" na partida seguinte |
| T-4 | `/events?pipeline=` só aceitava id; a interface usa o nome | Construção da interface | Aceita nome ou id |
| T-5 | `secret("NOME")` no corpo da pipeline gerava o aviso "chamada a função sem tag" | Demonstração pela CLI | Funções auxiliares da biblioteca marcadas; teste de regressão |
| T-6 | Ao voltar para a fila para nova tentativa, a tarefa ainda exibia o erro da anterior (`QUEUED  a tarefa terminou com código de saída 1`) | Demonstração pela CLI (`run --watch`) | Erro da tarefa limpo no início de cada tentativa (o da tentativa fica nela); teste de eventos |
| T-7 | Run cancelado na fila mostrava "9,9 s" de duração (tempo na fila) | Inspeção visual | Duração só a partir do início da execução; asserção no teste de navegador |
| T-8 | A roda do mouse sobre o grafo movia o grafo e a página não rolava; os cartões sumiam de vista | Inspeção visual | Roda rola a página (I-16); arraste move o grafo; zoom pelos botões |

Lacunas de verificação fechadas ao preencher as evidências:

| Critério | Lacuna | Teste novo |
|---|---|---|
| S2-15 | "Token obrigatório em toda rota exceto `/health`" era testado só em `/pipelines` | `test_every_route_except_health_requires_token`: as 33 operações do OpenAPI, sem token (32 dão 401; só `/health` responde) |
| S2-15 / roteiro G2 passo 6 | A CLI repetia a mensagem da API ("Envie 'Authorization: Bearer <token>'"), sem dizer o que fazer | A CLI diz que o token foi recusado e indica `pipeorc token reset`; asserção no teste |
| S2-11 | Permissão restrita da chave sem teste | `test_key_file_is_owner_only_on_posix` (roda em Linux e macOS) |

## 6. Avisos conhecidos que não afetam o resultado

- `PytestRemovedIn10Warning` vindo do próprio plugin `pytest-playwright` (o mesmo da Sprint 0).
- O aviso do asyncio no Windows (D-8) não apareceu nas execuções completas desta sprint.

## 7. Não coberto nesta sprint

- Executor Docker e a entrega de segredos a contêineres (Sprint 1; Docker ausente nesta máquina). A resolução de `${secret:}` no `env` do executor Docker tem teste de unidade.
- Linux: a suíte rodou só no Windows; o teste de permissão da chave do cofre ainda não foi executado (D-18).
- Disparo `schedule` de ponta a ponta no navegador (D-12): coberto por testes de unidade com relógio simulado e pela demonstração real.
