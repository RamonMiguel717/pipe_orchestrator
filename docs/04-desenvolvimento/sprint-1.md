# Sprint 1 — Nota de implementação

| Campo | Valor |
|---|---|
| Status | `Aprovado` — gate da Sprint 1 em 2026-12-06 |
| Período | 2026-12-06 |
| Branch | `sprint-1` (a partir de `sprint-2`) |
| Critérios | [sprint-1.md](../03-criterios-aceite/sprint-1.md) (S1-01 a S1-15) |
| Ordem | Depois da Sprint 2 e antes da Sprint 3, por decisão do PO (Docker instalado em 2026-12-06) |
| DoR | Aprovado com as decisões DoR-1 a DoR-5 |

## 1. O que foi construído

```
pipeorc/
  config.py                         [executor.docker] memory (1g), cpus (1.0), keep_failed_containers (false)
  doctor.py                         rótulos dos contêineres, contêineres esquecidos (lista e remoção),
                                    ping tolerante ao Docker Desktop "dormindo", caminho de instalação por usuário
  runner/run.py                     task.json pode trazer attempt_dir (artefatos de quem roda em contêiner)
  server/
    executors/docker.py             executor Docker: pull com progresso, montagens, env limpo, limites, logs em
                                    streaming, timeout, cancelamento, OOM, limpeza, tipo container
    executors/base.py               AttemptContext.task_type e on_event; AttemptResult.error; OnLog com ts opcional
    executors/local.py              fecha o transporte do subprocesso ao fim (D-8)
    engine/manager.py               confere os executores antes de o run começar; repassa eventos e motivos
    main.py                         registra o executor Docker; remove contêineres de um servidor anterior
  cli/main.py                       doctor --clean/--yes e linha "containers"; run --watch mostra o download
                                    (uma linha a cada 10 %)
  i18n/pt_BR.py                     textos do executor Docker, do doctor e do --watch
web/src/
  components/Layout.tsx             indicador do Docker: pronto, ou parado/não instalado com o motivo num clique
  pages/RunDetailPage.tsx           progresso do download da imagem na linha do passo
  utils/pull.ts                     estado do progresso a partir dos eventos pull.progress
exemplos/etl_docker.py              exemplo da demonstração (DoR-4)
requirements.lock                   novo: só execução, com hashes (DoR-5)
requirements-dev.lock               refeito com pip-tools, com hashes
```

### Montagens e variáveis de um passo em contêiner

| Dentro do contêiner | Origem na máquina | Modo |
|---|---|---|
| `/work` | diretório da tentativa (`task.json`, `inputs.json`, `outputs.json`, `artifacts/`) | leitura e escrita |
| `/pipeorc/run` | diretório do run (artefatos das tarefas a montante) | só leitura |
| `/opt/pipeorc/pipeorc` | pacote `pipeorc` (o runner e as tags, só biblioteca padrão) | só leitura |
| `/work/project` | pasta do arquivo da pipeline, quando `code.kind = module` | só leitura |

Variáveis: só o `env` da IR, os segredos da tarefa (`PIPEORC_SECRET_*`) e as do protocolo (`PIPEORC_RUN_ID`, `PIPEORC_TASK_ID`, `PIPEORC_WORKDIR`, `PYTHONPATH=/opt/pipeorc`). Nada do ambiente do servidor.

O tipo `container` monta só `/work` e roda o comando: texto vira `sh -c "<texto>"`; lista roda direto.

## 2. Decisões tomadas durante a implementação

| # | Decisão | Motivo | Contrato afetado |
|---|---|---|---|
| I-19 | O diretório do run é montado só leitura em `/pipeorc/run`, além da tentativa em `/work`. O `task.json` de dentro do contêiner ganha `attempt_dir` (tentativa relativa ao run), e o runner usa esse campo para registrar artefatos | Sem isso, um passo em contêiner não leria um artefato (ex.: DataFrame) de um passo anterior, e um passo seguinte não acharia o artefato que ele produziu | Protocolo do runner (aditivo): Emenda 1 do ADR-0009, aceita em 2026-12-06 |
| I-20 | O executor guarda a versão original do `task.json` como `task.host.json` e grava em `task.json` os caminhos do contêiner | O runner lê um único arquivo; a cópia ajuda a depurar | Nenhum |
| I-21 | Monta só o pacote `pipeorc`, não a pasta inteira do projeto do produto | O contêiner não enxerga `.venv`, documentos nem código que não precisa | Nenhum |
| I-22 | Rótulos além de `pipeorc.run` e `pipeorc.task`: `pipeorc.managed`, `pipeorc.attempt` e `pipeorc.home` (identifica a pasta de dados). O nome do contêiner leva 4 caracteres aleatórios no fim | O `doctor` de uma instalação não mexe em contêineres de outra (ex.: testes, demonstrações); nomes nunca colidem com um contêiner antigo | Nenhum |
| I-23 | Contêiner "esquecido" = do produto e já terminado; com o servidor parado, todos. `pipeorc doctor --clean` remove (pede confirmação; `--yes` pula). Ao ligar, o servidor remove os que ainda rodam de um servidor anterior | Contêiner rodando com o servidor ligado pertence a um run ativo; depois de uma queda, ninguém mais lê aquele contêiner | CLI nova (opções) |
| I-24 | Antes de cada run, o engine confere a saúde de cada executor que a pipeline usa (resultado guardado por 3 s). Pipeline só com passos Local roda normalmente com o Docker parado | Critério S1-11 sem atrasar runs em sequência | Nenhum |
| I-25 | O tempo do download da imagem não conta no tempo limite do passo. O progresso vira o evento `pull.progress` (`started`, `downloading` com porcentagem, `done`, `failed`), no máximo um a cada 0,5 s, e duas linhas no log do passo | Uma imagem grande numa rede lenta não deve estourar o `timeout` do código | API: tipo de evento novo (aditivo) |
| I-26 | "Horários preservados" (S1-05): cada linha guarda o horário em que foi escrita, informado pelo Docker (`logs(timestamps=True)`), convertido para a hora local. Se o relógio do Docker destoar do da máquina em mais de 2 s, vale a hora de chegada; o horário nunca volta no tempo nem passa da hora de chegada. *Revista em 2026-12-06 (C-12):* a primeira versão usava a hora de chegada | As linhas escritas antes de o leitor de logs se conectar chegam juntas; pela hora de chegada, pareciam escritas no mesmo instante. A VM do Docker Desktop pode atrasar o relógio depois de a máquina dormir, daí a tolerância | Contrato interno `OnLog` ganha `ts` opcional (o executor Local não usa) |
| I-27 | Memória sem swap (`memswap_limit` igual ao limite) | Com swap, o limite de 1 GB não valeria de fato e o passo ficaria lento em vez de falhar | Nenhum |
| I-28 | Estouro de memória vira a mensagem "o contêiner excedeu o limite de memória (1g) e foi encerrado", em vez de "código de saída 137" | Ressalva S0-31: o motivo precisa ser claro | Nenhum |
| I-29 | No `@container`, `${secret:...}` dentro do comando é recusado com mensagem; segredo entra só por `env` | O comando aparece no `docker inspect`; variável de ambiente não aparece nos logs (mascarada) | Nenhum |
| I-30 | Tolerância a um Docker Desktop lento: o diagnóstico espera até 20 s (antes 5 s); chamadas do executor até 120 s; se a criação do contêiner falhar por tempo, o contêiner criado tarde é removido | O Docker Desktop em economia de recursos leva segundos para acordar; numa execução, a criação levou mais de 30 s e deixou um contêiner para trás | Nenhum |
| I-31 | O indicador do cabeçalho consulta `/info` a cada 30 s (antes 60 s). Quando o Docker não está pronto, um clique mostra o motivo (o mesmo texto do `doctor`), sem depender de passar o mouse | Critério S1-12 pede o motivo visível | Nenhum (interface) |

## 3. Defeitos corrigidos de passagem

| # | Defeito | Correção |
|---|---|---|
| C-6 | O `doctor` não detectava o Docker Desktop instalado por usuário (`%LOCALAPPDATA%\Programs\DockerDesktop`) | Caminho incluído |
| C-7 | O `doctor` ainda dizia "SDK chega na Sprint 1" quando o pacote Python do Docker faltava | Mensagem nova: reinstalar o pipeorc |
| C-8 | Na primeira rodada, os testes Docker foram pulados porque o Docker Desktop estava "dormindo" e não respondeu em 5 s | Espera de até 20 s (I-30) |
| C-9 | Criação de contêiner que estoura o tempo do cliente deixava o contêiner no Docker | Remoção pelo nome (I-30) |
| C-10 | O README não mostrava a Sprint 2 aprovada | Tabela de estado atualizada |
| C-11 | O `run --watch` repetia o início e o fim do download da imagem, que já aparecem no log do passo | O `--watch` mostra só o progresso, uma linha a cada 10 % (`test_watch_lines_every_10_percent`). Achado na demonstração |
| C-12 | Linhas escritas pelo contêiner antes de o leitor de logs se conectar chegavam juntas e ficavam com o mesmo horário (na demonstração, "gravando lote 1/3" e "2/3", escritas com 1 s de intervalo, apareciam com 0,54 s) | Horário do Docker por linha (I-26 revista); teste com linhas que chegam juntas e teste de relógio destoante. Achado na inspeção visual. Depois da correção, a mesma pipeline mostrou 1,000 s entre os lotes |
| C-13 | Ao encerrar o servidor com um passo Docker rodando, a thread que lê os logs do contêiner tentava entregar linhas a um loop já fechado ("Event loop is closed" no log do servidor) | Entrega protegida: com o loop fechado, as linhas restantes são descartadas |

## 4. Itens herdados

| Item | Situação |
|---|---|
| Ressalva S0-31 (memória por tarefa) | Atendida: passo que estoura 128 MB falha com motivo claro e o servidor continua atendendo (`tests/docker/test_limits.py`) |
| Ressalva S2-12 (segredos no Docker) | Atendida: segredo em `params` e no meio de `executor.env` chega ao contêiner só por variável; mascarado no log; ausente de `task.json`, `inputs.json` e da API (`tests/docker/test_env.py`) |
| D-3 (lockfile) | Atendido com `pip-tools` (DoR-5): `requirements.lock` e `requirements-dev.lock` com hashes; README explica como regenerar |
| D-6 (cobertura em subprocesso) | Atendido: `patch = ["subprocess"]` do coverage mede o runner, a descoberta e a CLI quando rodam em subprocesso |
| D-8 (aviso do asyncio no Windows) | Mitigado: o executor Local fecha o transporte do subprocesso ao fim. O aviso não se repetiu nas execuções desta sprint, como já não tinha se repetido na Sprint 2 |

## 5. Dependências novas

| Pacote | Uso | Onde |
|---|---|---|
| `docker` 7.2.0 (traz `requests`, `urllib3`, `pywin32` no Windows) | SDK do Docker (DoR-1) | Execução |
| `pip-tools` 7.7.0 | Lockfiles com hashes (DoR-5) | Desenvolvimento |
| `types-docker` | Tipos para o mypy | Desenvolvimento |

## 6. Interface

- Cabeçalho: "Docker pronto" com ponto verde; quando parado ou não instalado, ponto âmbar ou cinza e o motivo num clique.
- Página do run: enquanto a imagem baixa, a linha do passo mostra "Baixando a imagem X… 45%" com uma barra. O log do passo registra "Baixando a imagem X..." e "Imagem X baixada em N s.", e depois "Iniciando o contêiner ...". Isso atende à conclusão 4 do spike B.2: não parecer travado nos primeiros segundos.
