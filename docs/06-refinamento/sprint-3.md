# Sprint 3 — Retrospectiva e débitos (ciclo DevOps)

| Campo | Valor |
|---|---|
| Status | `Aprovado` — gate da Sprint 3 em 2026-12-08, com ressalva no S3-13 (variante Docker) |
| Data | 2026-12-08 |
| Versão entregue | 0.4.0 (`pyproject.toml`, `pipeorc/__init__.py`, `web/package.json`) |

## 1. O que funcionou

- **DoR com as decisões fechadas antes de começar** (DoR-1 a DoR-11 e modelos de código). Nenhuma pergunta de produto parou a implementação: nome do bloco = id = função, posição fora da IR e portas pela assinatura já estavam decididos.
- **O construtor usa o mesmo registro das tags.** Não houve caminho novo de gravação: o `:validate` (S3-07) aplica as regras do `:register`, e a equivalência ampliada (S3-12) prova que as duas origens dão a mesma IR. O teste de equivalência roda também pelo modelo da interface, repetindo as ações da tela.
- **Modelo do construtor sem DOM** (`model.ts`, `validate.ts`, `history.ts`, `builderGraph.ts`). Validação, desfazer, portão e redução das ligações de ordem ficaram testáveis em unidade; os testes de navegador cuidam da interação.
- **Demonstração com a suíte já verde**, de novo, achou o que os testes não viam: blocos ilegíveis com 5 ou mais em linha (C-23). A correção também revelou dois defeitos reais de estado (C-22 e C-24).
- **Acessibilidade conferida por teste**, e não só por inspeção. O contraste foi calculado pela fórmula da WCAG e a navegação testada só pelo teclado. Isso achou dois problemas da Sprint 0: os rótulos em inglês e o tipo `test` abaixo de 3:1.

## 2. O que não funcionou ou custou mais que o previsto

| Ponto | Efeito | Ajuste |
|---|---|---|
| Digitar no Monaco pelo Playwright | A indentação automática do editor mudava o código digitado e os testes falhavam sem motivo aparente | Os testes colam o texto (evento de colar); registrado em `tests/e2e/builder_helpers.py` |
| Docker Desktop travado nesta máquina durante toda a sprint | A variante Docker do S3-13 e os 33 testes Docker não rodaram | Ressalva aceita no gate; vai para a Sprint 4. A variante Local do mesmo fluxo cobre o construtor |
| Falhas intermitentes só sob a carga do `check` | Um teste de layout estourou 5 s em paralelo; o teste de desfazer falhou uma vez em três rodadas | O de layout ganhou limite próprio. O de desfazer era defeito real (C-24), corrigido com teste de unidade. Lição: falha intermitente no `check` merece investigação, não repetição |
| Tamanho do Monaco | O JS da interface passaria de ~330 kB para ~3,2 MB | Editor num pedaço separado, carregado só no construtor (DoR-1); o principal segue em 334 kB |
| Formatação do código da interface | O projeto não tem o `prettier` nas dependências nem no `check`; uma passada sem a largura de 120 colunas reformatou arquivos em 80 | Revertido para 120; ver D-26 |
| Saída dos testes com o token do servidor de teste | Um erro de teste imprimiu o token de um servidor descartável | Toda saída de teste passou a ser filtrada antes de aparecer; ver D-27 |

## 3. Propostas para o PO decidir

Nenhuma nesta sprint. Os débitos abaixo têm o tratamento sugerido.

## 4. Débitos técnicos novos

| # | Débito | Impacto | Quando tratar |
|---|---|---|---|
| D-23 | Variante Docker do S3-13 não executada (ressalva do gate) | O caminho construtor → bloco no Docker só foi testado em partes (executor Docker na Sprint 1, construtor com executor Local nesta) | Sprint 4, item herdado, assim que o Docker Desktop responder |
| D-24 | Uma pipeline chamada `new` não abre em `/builder/new`, que é o endereço da pipeline nova | Raro; abre-se pelo detalhe da pipeline, mas o botão leva ao lugar errado | Sprint 4 (lista de usabilidade S4-12): trocar o endereço da nova (`/builder/nova` com nome proibido, ou `/builder?nova`) |
| D-25 | Na visão somente leitura, as caixas de escolha desligadas parecem ativas | Confunde, embora nada mude ao clicar | Sprint 4 (S4-12): estilo de campo desligado no construtor |
| D-26 | O `prettier` não está nas dependências da interface nem no `check` | A formatação do TypeScript depende de quem roda e com que opções | Sprint 4: `prettier` fixo no `package.json` com `printWidth: 120` e uma etapa `--check` no `check` |
| D-27 | Mensagens de erro dos testes de integração mostram o token do servidor de teste (`ServerHandle`) | Token descartável, de um servidor que só existe durante o teste; mesmo assim aparece em logs de CI | Sprint 4: mascarar o token na representação do `ServerHandle` |

## 5. Situação dos débitos anteriores

| # | Situação |
|---|---|
| D-1 (pipe fechado na CLI) | Aberto |
| D-2 (`logs --follow` de uma tarefa) | Aberto |
| D-7 (CI em nuvem) | Aberto; o remoto no GitHub já existe (enviado depois da Sprint 1) |
| D-9 (cruzamentos em grafos largos) | **Atendido** |
| D-10 (próxima tentativa de retry na API) | Aberto, na Sprint 4 |
| D-11 (interface não reabre `/events` depois de reiniciar o servidor) | **Atendido** |
| D-12 (gatilho `schedule` no navegador) | Aceito como está |
| D-13 (segredos e tokens pela interface) | Proposto para a Sprint 5 |
| D-14 (relógio injetado no engine) | Aberto |
| D-15 (fuso `local` e horário de verão) | Documentado; revisar na Sprint 5 |
| D-16 (altura fixa do grafo) | **Atendido** |
| D-17 (CLI mostra horários em UTC) | **Atendido** |
| D-18 (permissão da chave do cofre em Linux) | Aberto, com o CI (D-7) |
| D-19 (lockfiles só para Windows) | Aberto, com o CI (D-7) |
| D-20 (imagens baixadas ficam no Docker) | Aceito como está |
| D-21 (`doctor` sem a linha de contêineres com o Docker parado) | Aceito como está |
| D-22 (compartilhamento de pastas no Docker Desktop sem WSL2) | **Atendido** (opção A) |

## 6. Itens que vão para a próxima sprint

A Sprint 4 recebe a ressalva do S3-13 (D-23) como item herdado. D-24 a D-27 entram na lista de usabilidade e manutenção do S4-12. Fora isso, nenhum critério obrigatório da Sprint 3 fica pendente.
