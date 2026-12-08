# Sprint 3 — Nota de implementação

| Campo | Valor |
|---|---|
| Status | `Aprovado` — gate da Sprint 3 em 2026-12-08, com ressalva no S3-13 (variante Docker) |
| Período | 2026-12-07 |
| Branch | `sprint-3` (a partir de `fora-de-sprint-2026-12-07`) |
| Critérios | [sprint-3.md](../03-criterios-aceite/sprint-3.md) (S3-01 a S3-14) |
| DoR | Aprovado pelo PO em 2026-12-07 (DoR-1 a DoR-11 e modelos de código) |

## 1. O que foi construído

**Itens herdados (primeiro commit da sprint):** P-1 (passo pulado mostra só "o run não começou"; o motivo fica no run), D-17 (CLI no fuso da máquina), D-22 opção A (`doctor` confere o compartilhamento de pastas com o Docker Desktop sem WSL2), D-11 (a interface reabre `/events` depois de o servidor reiniciar), D-9 e D-16 (grafo com menos cruzamentos e altura que acompanha o desenho).

**Servidor:**
- `POST /api/v1/pipelines:validate` (S3-07): as mesmas regras do registro, sem salvar; devolve erros no formato único, as portas de cada bloco e o que mudaria em relação à versão atual.
- Código inline (S3-11, DoR-4, DoR-6): sintaxe com a linha, função com o nome do bloco no nível de cima, portas pela assinatura (`*args`/`**kwargs` recusados), cada porta com ligação, valor ou padrão; 64 KB por bloco e 100 blocos por pipeline.
- DoR-7: nome já usado por outra origem (código ou construtor) responde 409 com a mensagem dizendo qual.
- `GET /api/v1/pipelines/{ref}/versions/{n}/code` (S3-10): o código de cada tarefa. Inline volta como está; de tags, o trecho da função no arquivo (do primeiro decorador ao fim da função, lido com `ast`). Arquivo sumido, grande demais ou ilegível volta como aviso por tarefa, não como erro da requisição.
- `GET /api/v1/pipelines/{ref}/diff?from=&to=` (S3-08): blocos adicionados, removidos e alterados entre duas versões quaisquer.

**Interface — construtor (`/builder/new` e `/builder/<nome>`), carregado só quando aberto:**
- Paleta com os 9 tipos, ícone, cor e modelo de código; `branch` e `wait` com o aviso da Sprint 4 (S3-01).
- Metadados, adicionar, renomear (atualiza `def` e ligações), remover com confirmação, desfazer/refazer com 50 passos, aviso ao sair com mudanças (S3-02, DoR-8).
- Editor Monaco local com realce de Python; as portas saem da assinatura na hora (S3-03, DoR-1, DoR-4).
- Ligações de dados por arraste ou pelas propriedades; ligação de ordem por ação explícita, tracejada; portão automático do `test` com selo e opção de desligar (S3-04, DoR-5).
- Propriedades: tentativas, tempo limite, Local/Docker com imagem e variáveis, valores literais, nome (S3-05).
- Validação no cliente com a lista de problemas apontando o bloco, e conferência no servidor 0,7 s depois da última mudança (S3-06, S3-07).
- Salvar pelo mesmo `POST /pipelines:register` das tags; quadro de versões com comparação (S3-08).
- Executar e acompanhar na mesma tela: cor por estado em cada bloco, log do bloco selecionado (S3-09).
- Pipeline de tags como blocos somente leitura, com o código do arquivo e exportação YAML/JSON (S3-10).
- No detalhe da pipeline: "Abrir no construtor" (construtor) ou "Ver como blocos" (tags); na lista, "Nova pipeline".

**Testes de equivalência (S3-12):** três pipelines de referência (linear, fan-out/fan-in, portão com `wait_for`) escritas com tags em `tests/equivalence/fixtures/`, montadas bloco a bloco pelo `PipelineBuilder` e pelo modelo da interface (`web/tests/builderEquivalence.test.ts`, que repete as ações da tela). As três dão a mesma IR semântica.

## 2. Decisões tomadas durante a implementação

| # | Decisão | Motivo | Contrato afetado |
|---|---|---|---|
| I-32 | O primeiro salvamento troca o endereço para `/builder/<nome>` sem recarregar a tela | Recarregar perdia a mensagem "Versão 1 salva." e o histórico de desfazer | Nenhum |
| I-33 | O `after` gravado é a redução transitiva, como nas tags; o desenho mostra só essas ligações de ordem, e uma espera já garantida por outro caminho aparece nas propriedades com o selo "já garantido" | Sem isso, tags e construtor dariam IR diferente (S3-12) e o desenho teria setas redundantes | Nenhum |
| I-34 | **Executar** roda sempre a versão salva; com mudança não salva o botão fica desligado e explica por quê | Rodar um rascunho não salvo criaria um run sem versão correspondente | Nenhum |
| I-35 | Valor literal de parâmetro: o que for JSON válido vira número, booleano, lista ou objeto; o resto vira texto. Texto que parece JSON aparece entre aspas ao reabrir | Quem digita `10` quer número; quem digita `vendas` quer texto | Nenhum |
| I-36 | O desfazer junta digitação seguida (até 1,2 s entre teclas) num passo só | Desfazer letra por letra esgotaria os 50 passos num parágrafo | Nenhum |
| I-37 | Bloco de contêiner nasce com `alpine:3.20` e `echo "olá do contêiner"`, sem código | Modelo do tipo `container` aprovado no DoR | Nenhum |
| I-38 | **Muda a cor do tipo `test`** de âmbar 600 (`#d97706`) para âmbar 700 (`#b45309`), também no grafo de leitura | A 600 dava 2,9:1 contra o fundo claro da paleta, abaixo do mínimo de 3:1 para ícones e bordas (S3-14) | Nenhum (só interface) |
| I-39 | Rótulos de acessibilidade do React Flow em português nos dois desenhos (nós, ligações, controles de zoom); cada ligação tem um nome lido pelo leitor de tela ("Dados de extrair para o parâmetro dados de transformar") | A biblioteca vem com os rótulos em inglês | Nenhum |
| I-40 | Arquivo exportado: `<nome>.v<N>.yaml` ou `.json` | Identifica a versão exportada | Nenhum |
| I-41 | O Monaco carrega só o worker básico do editor e o realce de Python (sem servidor de linguagem); a interface do editor vem em pt-BR | Mantém o pedaço do editor no tamanho medido abaixo; a validação de verdade é do servidor (DoR-4) | Nenhum |

| I-42 | **Legibilidade do desenho** (achado da demonstração do gate): a paleta virou uma faixa acima do desenho (a descrição de cada tipo fica na dica do botão); o bloco tem 200 px em vez de 236, com menos espaço entre colunas; o nome do bloco ocupa a largura toda (o tipo segue na cor, no ícone e na dica) | Com 5 blocos em linha, o enquadramento descia a zoom ~0,5 e o texto ficava com ~6 px; agora fica perto de 0,9 | Nenhum (só interface) |
| I-43 | O enquadramento automático não desce abaixo do zoom 0,7. Desenho que não cabe assim começa pelo primeiro bloco, mostra um aviso ("arraste o fundo para ver o resto…") e mantém à vista o bloco selecionado (o recém-adicionado ou o escolhido na lista). O botão de enquadrar do canto continua mostrando tudo, em qualquer tamanho | Encolher até caber deixava pipelines longas ilegíveis | Nenhum |
| I-44 | Ligação de ordem chega ao bloco pela esquerda, na altura do nome | Chegando por cima, a seta tracejada dava a volta no bloco | Nenhum |

**Tamanho do Monaco (DoR-1):** o editor fica num pedaço separado, `CodeEditor-*.js`, com **2,85 MB (736 KB gzip)**, baixado só quando o construtor abre um bloco. O JS principal ficou em **333 KB (102 KB gzip)**. O aviso de pedaço grande do Vite subiu para 3.000 KB por causa desse pedaço.

## 3. Defeitos corrigidos de passagem

| # | Defeito | Correção |
|---|---|---|
| C-14 | Depois do primeiro salvamento a mensagem de confirmação sumia (a tela era montada de novo) | I-32 |
| C-15 | Ao ligar o terceiro bloco, ele ficava fora da área visível | O desenho reenquadra quando muda bloco ou ligação |
| C-16 | Ligação de portão redundante desenhada junto com a ligação de dados | I-33 |
| C-17 | Na visão somente leitura de tags, as portas apareciam como "não deu para ler a assinatura" | A tela usa o código do arquivo para ler as portas |
| C-18 | Tentar digitar no editor somente leitura não explicava nada | Aviso "A origem desta pipeline é o código…" ao lado do editor |
| C-19 | Depois de renomear ou remover um bloco, o editor podia mostrar o código antigo | O editor confere o texto do modelo ao trocar de bloco |
| C-20 | Rótulos em inglês ("Zoom In", "Edge from X to Y") no grafo de leitura desde a Sprint 0 | I-39 |
| C-21 | Contraste do tipo `test` abaixo de 3:1 desde a Sprint 0 | I-38 |
| C-22 | Um quadro depois de adicionar um bloco, as propriedades ainda eram do bloco anterior (a seleção do novo vinha num efeito); um ajuste feito nesse instante ia para o bloco errado. Achado ao montar uma cadeia longa nos testes | A seleção do bloco novo acontece na mesma renderização em que ele aparece; o ajudante `add_block` dos testes espera o bloco novo ficar selecionado |
| C-23 | Blocos ilegíveis com 5 ou mais em linha (demonstração do gate) | I-42 e I-43 |
| C-24 | Uma ação sem efeito (o editor avisando "mudou" com o mesmo texto ao sincronizar o modelo, ou uma propriedade posta no mesmo valor) criava um passo vazio no histórico; o primeiro Desfazer não fazia nada visível. Apareceu como falha intermitente do teste de desfazer no `check` | O redutor só registra o passo quando algum campo do bloco muda de fato; teste unitário novo |

## 4. Itens herdados

| Item | Situação |
|---|---|
| P-1 | Feito |
| D-9, D-16 | Feitos; o construtor usa o mesmo layout (agora genérico em `web/src/graph/layout.ts`) |
| D-11 | Feito |
| D-17 | Feito |
| D-22 (opção A) | Feito |

## 5. Dependências novas

| Pacote | Versão | Uso |
|---|---|---|
| `monaco-editor` | 0.58.0 (fixa) | Editor de código (DoR-1), empacotado na interface |
| `@monaco-editor/react` | 4.7.0 (fixa) | Componente React do Monaco, configurado para usar o pacote local em vez do CDN |

## 6. Limitações conhecidas

- Uma pipeline chamada `new` não abre em `/builder/new` (o endereço é o da pipeline nova). Abra pelo detalhe da pipeline.
- A posição dos blocos não é guardada (DoR-3): o desenho é sempre automático.
- O caminho completo com Docker (S3-13, variante Docker) não rodou nesta máquina: o Docker Desktop está travado. A variante Local do mesmo fluxo passou.
