# Sprint 2 — Retrospectiva e débitos (ciclo DevOps)

| Campo | Valor |
|---|---|
| Status | `Aprovado` — gate da Sprint 2 em 2026-11-30 |
| Data | 2026-11-30 |
| Versão entregue | 0.2.0 (`pyproject.toml`, `pipeorc/__init__.py`, `web/package.json`) |

## 1. O que funcionou

- **Relógio injetado no agendador.** As políticas de disparos perdidos e de sobreposição foram testadas em segundos, com datas simuladas, em vez de esperar minutos reais. A demonstração real confirmou o comportamento com o servidor de verdade.
- **API fechada antes da interface.** A interface foi construída em paralelo, depois que as rotas e os contratos estavam prontos e testados; o trabalho dela não exigiu nenhuma mudança no servidor.
- **Testes de ponta a ponta pegaram um defeito que nenhum outro teste pegava** (ver T-1 abaixo).
- **Testes de integração com servidor real** de novo mostraram o comportamento de encerramento e de recuperação que um teste em memória esconderia.
- **Inspeção visual e demonstração pela CLI, com a suíte já verde,** acharam 4 defeitos que nenhum teste pegava (T-5 a T-8 no relatório de testes) e duas lacunas de verificação (S2-11 e S2-15). Cada um ganhou um teste. Usar o produto como o usuário usaria continua obrigatório antes do gate.

## 2. O que não funcionou ou custou mais que o previsto

| Ponto | Efeito | Ajuste |
|---|---|---|
| T-1: o runner usava `setdefault` para `PIPEORC_WORKDIR`, `PIPEORC_TASK_ID` e `PIPEORC_ARTIFACTS` | Um valor herdado do ambiente do servidor apontava a tarefa para o diretório de outra tentativa. Nos testes, um teste de unidade vazava a variável e o teste de retry passava a ver a tentativa errada | O runner sempre sobrescreve; os testes do runner isolam o ambiente; teste de regressão no executor |
| T-2: criar um agendamento fora da coleção carregada da pipeline | Podia duplicar o agendamento da definição dentro de uma mesma sessão | O agendamento é anexado à coleção; teste de sincronização |
| Encerramento normal × queda | O primeiro desenho tratava os dois iguais | Encerramento registra o motivo na hora e mata os processos; queda é corrigida na partida seguinte |
| Um teste de navegador pareceu instável | Levou a uma correção errada (aumentar a espera) antes de achar a causa real (T-1) | Ler o "valor atual" do erro antes de mexer em tempo de espera |
| Os critérios foram verificados pelo caminho principal, não por toda a superfície | S2-15 ("toda rota exige token") era testado em uma rota só; S2-11 (permissão da chave) não tinha teste | Teste que percorre as 32 operações do OpenAPI; teste da permissão em Linux. Ao escrever as evidências, conferir o critério palavra por palavra |
| A interface da Sprint 0 tinha uma decisão que atrapalhava páginas compridas | A roda do mouse movia o grafo e a página não rolava | Comportamento trocado (I-16 na nota de implementação); aceito pelo PO no gate |

## 3. Débitos técnicos

| # | Débito | Impacto | Quando tratar |
|---|---|---|---|
| D-10 | A API não informa quando será a próxima tentativa de um retry | A interface mostra "aguardando nova tentativa", sem contagem regressiva | Sprint 4 (observabilidade) |
| D-11 | A interface não reabre o fluxo `/events` se o servidor reiniciar | A atualização ao vivo cai até recarregar a página; a consulta periódica cobre o essencial | Sprint 3 |
| D-12 | O gatilho `schedule` não é testado de ponta a ponta no navegador | Exigiria esperar um minuto real; coberto por testes de unidade e pela demonstração real | Aceito como está |
| D-13 | Segredos e tokens só pela CLI e pela API | Não exigido pelos critérios; a interface não gerencia segredos | Proposta para a Sprint 5 |
| D-14 | O engine não recebe relógio injetado (só o agendador) | Testes de timeout e backoff usam tempo real curto | Reavaliar se os testes ficarem lentos |
| D-15 | Fuso `local` usa o deslocamento do momento do cálculo | Em fusos com horário de verão, disparos perto da troca podem andar uma hora; o Brasil não tem horário de verão hoje | Documentado: preferir nomes IANA; revisar na Sprint 5 |
| D-16 | O grafo tem altura fixa de 520 px | Pipelines pequenas deixam muito espaço vazio na tela | Sprint 3 (junto com D-9, cruzamentos em grafos largos) |
| D-17 | A CLI mostra horários de agendamento em UTC (`próximo disparo (UTC): …`); a interface mostra no horário local | Leitura menos direta na CLI | Sprint 3 |
| D-18 | A permissão da chave do cofre só é restringida em Linux e macOS; o teste dela ainda não rodou (não há CI em Linux) | No Windows vale a proteção da pasta do usuário | Com o CI (D-7); ressalva registrada em S2-11 |

## 4. Situação dos débitos da Sprint 0

| # | Situação |
|---|---|
| D-1 (pipe fechado na CLI) | Aberto |
| D-2 (`logs --follow` de uma tarefa) | Aberto |
| D-3 (lockfile completo) | Parcial: `requirements-dev.lock` regenerado com as dependências novas; separação execução/desenvolvimento continua na Sprint 1 |
| D-6 (cobertura em subprocesso) | Aberto, na Sprint 1 |
| D-7 (CI em nuvem) | Aberto, depende do remoto no GitHub |
| D-8 (aviso do asyncio no Windows) | Não apareceu nas três execuções completas desta sprint; mantido aberto até confirmar a causa, na Sprint 1 |
| D-9 (cruzamentos em grafos largos) | Aberto, na Sprint 3 |

## 5. Itens que vão para a próxima sprint

A Sprint 1 (Docker) mantém os itens herdados da Sprint 0. Desta sprint, nenhum item obrigatório fica pendente; os débitos acima seguem as sprints indicadas.
