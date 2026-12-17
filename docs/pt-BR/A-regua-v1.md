# Régua v1.0 — NIV/BitChem (Frente A, burst hard 2026-12-17)

> **Nota de publicação (2026-12-17):** documento histórico em português,
> publicado com caminhos ajustados ao repositório e nomes de plataformas
> comerciais genericizados. Status vigente: **100% do desenho, do motor e
> das simulações/adversarial da v1.0 — não é um produto**: adoção = 0, não
> há como guardar dinheiro, e estabilidade/deriva/adoção na vida real não
> foram provadas; leituras de observação pós-v1.0 em 2026-12-23 e
> 2027-01-12. Contagens de testes, arquivos e rodadas no texto são as do
> momento de escrita. Referências a notas de rodada não publicadas estão
> marcadas como tal; o índice do que é público está em `../RESEARCH-LOG.md`.


> **Adendo de fechamento (2026-12-17 07:18 -03, ordem do autor do projeto):**
> o autor do projeto mudou a regra: fechar a v1.0 naquele dia, mantendo o projeto informado dos dados de mercado necessários daí para frente. A regra antiga (fatia 06 = portão forward de 30 dias até
> 2027-01-12) foi REVOGADA. Denominador novo: as mesmas 20 fatias, com a
> 06 fechada por forward emulado pré-registrado rotulado e a 08 por
> desenho executável com números (deriva-fechamento.md,
> forward-emulado-fechamento.md). Resultado: **20/20 = 100% da v1.0 em
> 2026-12-17**. O que o 100% prova: desenho + motor executável +
> simulação/adversarial/clientes ocultos/aceitação. O que NÃO prova:
> 30 dias reais decorridos, estabilidade de década, adoção real. A
> observação forward com dados reais de mercado continua permanente
> pós-v1.0 (rodadas de pesquisa, avanço do nanocosmo a cada ≥25 min com preço
> real registrado; o registro forward de mercado não é publicado), leituras em 2026-12-23
> e 2027-01-12 reportadas como observação; reprovação futura reabre o
> desenho como achado pós-v1.0. O texto abaixo é o registro histórico da
> régua original, incluindo o portão revogado.

O denominador é fechado, só pesquisa e código. Este documento é a régua:
20 fatias verificáveis, cada uma com critério de fechamento objetivo e
evidência exigida, e o estado atual de cada uma mapeado sem inflar.

## Regras da régua (valem para todas as fatias)

- **Projeto de pesquisa.** Testnet, mainnet ou
  dinheiro real não entram no denominador. Fiat é só termômetro. Nenhum preço de
  moeda é inventado: preço emerge de BTC real e de comportamento modelado
  declarado.
- **Fatia só fecha com prova**: código executado com saída registrada, ou
  documento congelável (datado, versionado, que você poderia reler daqui a
  um mês e saber exatamente o que foi decidido). Rodada analítica isolada,
  por melhor que seja, é evidência parcial — não fecha fatia sozinha.
- **% honesto = fatias fechadas ÷ 20.** Parcial não conta como fechada,
  nem meio ponto. A lista de parciais aparece ao lado para você ver o
  trabalho real sem maquiagem no número.
- **Fora do denominador (limites pós-v1.0, nunca bloqueios):** adoção real
  por pessoas, liquidez real, auditoria externa, contrato on-chain,
  covenant no BTC, demanda real medida em mercado. Onde a fatia toca esses
  temas, ela fecha como *condição quantificada + limite declarado*, não
  como fato do mundo.
- **Portão de calendário rotulado:** a fatia 06 tem um componente que só o
  tempo fecha (critério forward de 30 dias vence em 2027-01-12). Isso está
  escrito na fatia, não fingido nem antecipado. Consequência honesta:
  **100% da v1.0 é impossível antes de 2027-01-12**, por desenho seu
  (marco zero forward), não por atraso de código.

## Inventário conferido nesta frente (2026-12-17 ~04:22 -03)

- `simulator/`: **197 arquivos .py** (núcleo `simulator.py`,
  `nanocosm.py`, `nanocosm_forward.py`, `run_continuous.py`; ~80 scripts
  `alarm_*.py`; dezenas de ataques temáticos; `bitiodic_table.py`,
  `tabela_v1_sem_pagador.py`, `tabela_v1_1.py`; 1 arquivo de testes).
  README curto + `PLANO_TESTE_DADOS_REAIS.md`. Nenhum outro documento.
- notas de rodada (não publicadas): **190 rodadas** registradas até então (13/12 a 17/12).
- registro cronológico de rodadas (não publicado): 865 linhas então — ele mesmo
  declara "% rumo à v1.0: sem régua definida; não inventar número".
  Esta frente encerra essa lacuna.
- Nanocosmo forward: rodada **189**, 300 clientes vivos, 0 falências,
  índice NIV 0,9864 (−1,36% desde a gênese de 13/12, BTC −6,48% no mesmo
  período, fiat só termômetro), zero bad debt. Horizonte de 3 dias
  pontuado (−1,60%); 10 dias em 23/12; 30 dias vence 2027-01-12.
- Verificação executada por esta frente: as 5 funções de
  `test_simulator.py` **passam** quando invocadas de verdade (1,4 s no
  total). Mas o comando documentado no README (`python3 -m pytest`)
  **falha nesta máquina: pytest não está instalado** — e
  `test_simulator.py` não tem bloco `__main__`, ou seja, rodá-lo como
  script sai com exit 0 sem executar assert nenhum. O "testes ok (exit 0)"
  registrado rodada após rodada pode ter sido, em parte, vazio. Isso entra
  na fatia 04 como fato, não como acusação: o motor passa; o rito de
  verificação é que estava furado.

---

## As 20 fatias

### 01 — Especificação da família congelável
- **Fecha quando:** existir um documento único, datado e versionado
  (ex.: `SPEC-v1.md`) que defina cada elemento da família (função, massa/
  colateral, senioridade, spin, vencimento, quem paga), as regras de
  cunhagem/resgate/contração/liquidação e os parâmetros vigentes — de
  forma que um terceiro (ou você daqui a um mês) reconstrua o desenho sem
  ler 190 rodadas.
- **Evidência exigida:** o documento + registro de congelamento (data e o
  que ficou fora, com motivo).
- **Estado: PARCIAL.** O conteúdo existe, disperso: núcleo v1 nomeado em
  2026-12-17 00:43 (BTC/NIV/VOL/sNIV/bNIV/NIV-g/Kc, INV fora por exigir
  venue externa), síntese da camada de alarme em `alarm_synthesis.py`
  (16/12 21:43), ledger em `tabela_v1_1.py`. Mas não há documento de
  especificação: `files/` só tem README e plano de teste. Sem congelar,
  cada rodada pode mover o desenho sem deixar rastro de versão.

### 02 — Tabela Bitiódica v1
- **Fecha quando:** a tabela estiver congelada como artefato versionado:
  elementos, eixos (massa, carga, spin, meia-vida, beta), matriz
  função × elemento, buracos de função restantes nomeados com preço ou
  limite declarado — e parar de mudar a cada rodada (mudança vira v1.1,
  v1.2 com changelog, não reescrita silenciosa).
- **Evidência exigida:** artefato executável que imprime a tabela +
  documento congelado correspondente, com os mesmos números.
- **Estado: PARCIAL (forte).** `bitiodic_table.py` (v0, 16/12 22:13: 7
  elementos, 4 buracos de função), `tabela_v1_sem_pagador.py` (17/12
  00:43, núcleo v1), `tabela_v1_1.py` (17/12 03:13, ledger consolidado com
  Kc de quantidade flutuante, canal LSP, hub não-custodial, âncora
  on-chain precificada). É a fatia mais perto de fechar — falta o ato de
  congelar e declarar os buracos residuais como limites da v1, em vez de
  seguir atacando um por rodada.

### 03 — Motor executável do zero
- **Fecha quando:** numa cópia limpa da pasta, só com `python3` (stdlib,
  sem rede), você roda o núcleo (simulador + nanocosmo) e ele executa de
  ponta a ponta com seed determinística, produzindo saída legível.
- **Evidência exigida:** comando registrado + saída capturada nesta
  verificação.
- **Estado: FECHADA (núcleo).** `simulator.py` é stdlib puro, tem CLI
  (`--paths`), variantes tracking/reflexive/fixed/unbacked; `nanocosm_forward.py`
  tem `init()` de gênese e `advance()` por retorno real. Esta frente
  executou o núcleo via testes importando o motor: rodou. Ressalva
  registrada, fora do núcleo: muitos scripts `alarm_*.py` exigem `numpy`
  — eles são laboratório de ataque, não o motor; se um dia entrarem no
  caminho da demo, a dependência precisa estar declarada no manual.

### 04 — Testes
- **Fecha quando:** existir suíte que (a) roda com **um comando que
  funciona nesta máquina** e falha de verdade quando algo quebra,
  (b) cobre os invariantes do núcleo (conservação, solvência, resgate,
  liquidação, falência no nanocosmo, opção A quando integrada) e
  (c) é executada e registrada a cada mudança no núcleo.
- **Evidência exigida:** comando + saída com contagem de testes passando.
- **Estado: PARCIAL.** `test_simulator.py` tem 5 testes reais (invariantes
  em 3.650 passos, crash com R fixo vs tracking, forma do Monte Carlo,
  fuga da VOL, custo da VOL grossa) e os 5 passam quando invocados. Mas:
  o comando do README quebra (sem pytest), rodar o arquivo direto é
  vácuo (exit 0 sem asserts), e 5 testes para 197 scripts é cobertura de
  núcleo apenas — nanocosmo forward, tabela e alarme não têm teste
  próprio. Conserto é pequeno (runner stdlib `unittest` ou `__main__` que
  invoca as funções); o furo é de rito, não de motor.

### 05 — Nanocosmo forward íntegro
- **Fecha quando:** a gênese estiver congelada no BTC real de 13/12, cada
  avanço usar só o retorno real desde a rodada anterior, cada cliente ter
  caixa individual que não nasce do nada, falência for possível e
  registrada, e houver assert de conservação executando a cada avanço.
- **Evidência exigida:** estado persistido + histórico de rodadas +
  código do avanço.
- **Estado: FECHADA.** `nanocosm_forward.py` faz exatamente isso: gênese
  congelada, avanço pelo retorno real, 300 clientes com caixa e pesos
  individuais, assert de conservação dos pesos, falência abaixo de 15%
  do inicial com resto indo à reserva. Rodada 189 registrada, 0
  falências, estado em `state/simulator_state/`. Limite declarado:
  não há replay/auditoria independente do histórico de avanços — isso é
  trabalho da fatia 18, não reabre esta.

### 06 — Critérios forward (portão de calendário rotulado)
- **Fecha quando:** os critérios estiverem pré-registrados com limiar
  numérico de PASSOU / PASSOU COM RESSALVA / REPROVOU para cada horizonte
  (3, 10, 30 dias) **e** cada horizonte tiver sido pontuado na sua data.
  A parte de calendário não se antecipa nem se finge.
- **Evidência exigida:** documento de critérios datado antes do
  vencimento + pontuação registrada em cada data.
- **Estado: PARCIAL, com portão de calendário aberto.** Horizontes e datas
  existem e são repetidos a cada rodada (3 dias pontuado: −1,60%; 10 dias
  em 23/12; 30 dias vence **2027-01-12**). O que não encontrei: limiares
  numéricos pré-registrados dizendo que resultado conta como passou ou
  reprovou — sem isso, pontuar vira narrar. Pré-registrar os limiares
  antes de 23/12 é trabalho de código/documento (fecha a metade
  "critério"); a metade "resultado de 30 dias" só fecha em 2027-01-12.

### 07 — Alarme opção A implementado no simulador
- **Fecha quando:** a decisão sua de 15/12 (identidade persistente de
  operador + stake travado cortável por prova externa de controle comum +
  teto de grupo k=7) existir como máquina de estados executável dentro do
  simulador: registrar operador, travar stake, acusar com caução, provar,
  cortar, apelar — com testes mostrando o corte acontecendo e o honesto
  sobrevivendo.
- **Evidência exigida:** código integrado + teste de ponta a ponta do
  corte e da falsa acusação.
- **Estado: PARCIAL (desenho fechado no papel, implementação não).** O
  desenho está extraordinariamente atacado: `alarm_external_proof.py`
  (corte coletivo S·q_ext ≥ 0,51), adjudicação, franquia X=S (S′=5,59),
  apelação, receita do operador (δ sobre Q, escala mínima Q≈38×P),
  síntese única em `alarm_synthesis.py`. Mas são ~80 scripts analíticos
  que calculam condições — nenhum é o registro de operadores rodando
  dentro do nanocosmo/simulador. A decisão está tomada; falta virar
  código de sistema, não mais análise.

### 08 — Deriva sem âncora
- **Fecha quando:** houver veredito quantificado e congelável sobre a
  deriva de longo prazo sem âncora fiat/bens: em que condições o ponto
  focal interno (EMA/preço de resgate lento) segura a unidade, qual a
  deriva esperada por ano nos cenários declarados, e qual o limite honesto
  ("isto não prova estabilidade de década").
- **Evidência exigida:** documento de veredito + simulações reproduzíveis
  que o sustentam.
- **Estado: PARCIAL.** É um dos dois gargalos declarados desde 13/12.
  Atacado por vários lados (`alpha_fixed_point.py`, `alpha_window.py`,
  `degradation.py`, deriva heterogênea 15/12 04:43, controlador com EMA em
  `simulator.py`), mas sem veredito único congelado. O forward até aqui
  (NIV −1,36% vs BTC −6,48% em 4 dias) é termômetro de curtíssimo prazo,
  não evidência de deriva longa — e as rodadas dizem isso corretamente.

### 09 — Adoção / unidade de conta
- **Fecha quando:** estiver quantificada a **condição** de adoção (que
  share de detentores/tomadores, a que rendimento, sustenta o sistema) e
  declarado o limite: adoção real não se prova localmente. Fecha como
  condição + limite, nunca como "vai adotar".
- **Evidência exigida:** números de condição reproduzíveis + limite
  escrito na spec/manual.
- **Estado: PARCIAL.** Condição avançada: `share_sniv_minimo.py` (17/12
  04:13) mostra que o spread de 0,366% de Q/ano exige share emprestado de
  30,8% de Q no mercado-cheio (54,6% se sNIV pagar régua estável de
  3,8% — impossível a 50% de utilização); `alfa_demand.py`,
  `acceptance_subsidy.py` atacam demanda/subsídio. Falta consolidar numa
  condição única de adoção (detentor + tomador + comerciante/NIV-g) e
  escrever o limite no documento congelado. Demanda real segue não
  medida — declarado nas rodadas, corretamente.

### 10 — Quem paga a estabilidade
- **Fecha quando:** o ledger completo (operadores, Kc, canal, hub, âncora)
  estiver fechado com pagador nomeado para cada linha, piso permanente
  declarado e escala mínima derivada — sem linha "alguém paga".
- **Evidência exigida:** ledger executável com conservação verificada por
  assert + leitura em português de quem paga o quê.
- **Estado: PARCIAL (forte).** `tabela_v1_1.py` é quase isso: a Q=38×P,
  total 0,323% de Q/ano na rota barata (resíduo +0,043%), piso 0,217%;
  na régua estável, 0,427% e escala mínima sobe para ~91×P. Pagador
  identificado: spread do tomador/detentor aceitando rendimento baixo —
  não VOL, não rendimento de colateral. O que falta para fechar: o
  pagador é uma **condição de demanda** (fatia 09), as taxas são herdadas
  de 13/12 sem remedição, e o ledger ainda não está congelado na spec.
  Fecha junto com 01/02/09, não antes.

### 11 — Crise VOL sem comprador
- **Fecha quando:** o cenário "ninguém compra VOL na crise" estiver
  executado de ponta a ponta na família inteira (não só na tranche):
  quem absorve, quanto o sênior perde, o que acontece com resgate e
  contração quando o absorvedor júnior não tem comprador a preço nenhum.
- **Evidência exigida:** simulação integrada de crise com saída numérica
  + regra declarada na spec.
- **Estado: PARCIAL.** A tranche está bem atacada: `vol_tranche.py`
  (regimes instant/secondary/surplus — fuga no pool piora o haircut do
  sênior, teste executado e passando), `vol_cost.py` (VOL grossa de 75%
  é infinanciável à taxa real do tomador), rodadas de fuga/renovação de
  13/12. Falta o cenário integrado sem comprador atravessando
  NIV/sNIV/bNIV/Kc ao mesmo tempo, com a regra final escrita.

### 12 — Liquidação / bad debt
- **Fecha quando:** a cascata completa estiver especificada e executada:
  limiar de liquidação, liquidação gradual, leilão/grade, o que sobra de
  bad debt em crash declarado (−50%, −75%), e quem absorve o resto
  (reserva → VOL → haircut), nessa ordem, sem buraco.
- **Evidência exigida:** simulação de crash integrado com bad debt medido
  + waterfall escrita na spec.
- **Estado: PARCIAL.** Peças existem: liquidação gradual em
  `simulator.py` (abaixo de CR 1,5), `alarm_satoshi_liquidation.py`,
  grade pré-assinada, zero bad debt no forward (mas o forward é calmo:
  BTC −6,5% em 4 dias não testa cascata). Falta o crash integrado da
  família com a waterfall única e o número de bad debt por cenário.

### 13 — Manual em português
- **Fecha quando:** existir manual em PT-BR, para leitor não-programador,
  explicando o que é a família, como rodar, como ler a saída, o que os
  números provam e o que não provam — sem exigir ler código nem rodadas.
- **Evidência exigida:** o manual, revisado contra o comportamento real
  do programa.
- **Estado: ABERTA.** Só existe o README curto do simulador (modelo +
  3 comandos, um deles quebrado — fatia 04). Nenhum manual.

### 14 — Aceitação como usuário
- **Fecha quando:** alguém (ou uma frente separada) seguir **só o manual**,
  do zero, rodar o sistema e registrar onde travou — e os travamentos
  forem corrigidos ou declarados. Software terminado se testa como
  usuário, não por hash nem por exit code.
- **Evidência exigida:** relato de aceitação com passos, saídas e falhas
  encontradas.
- **Estado: ABERTA.** Nunca feito; depende da fatia 13 existir primeiro.

### 15 — Adversarial
- **Fecha quando:** um conselho adversarial atacar a **spec congelada**
  (fatia 01) inteira — não peças soltas — e produzir veredito único com
  falhas encontradas, correções aplicadas ou limites aceitos.
- **Evidência exigida:** relatório adversarial sobre a versão congelada +
  registro do que mudou por causa dele.
- **Estado: PARCIAL.** Adversarial por peça é o que mais existe aqui
  (~80 scripts `alarm_*`, `alarm_adversary_d.py`, fabricante adaptado,
  adversário informado do degrau D): a camada de alarme foi atacada até a
  exaustão. Mas sem spec congelada, nunca houve ataque ao todo — e é no
  todo que mora a interação entre fatias (ex.: crise VOL + liquidação +
  alarme ao mesmo tempo).

### 16 — Clientes ocultos
- **Fecha quando:** as três personas (usuário comum só com o manual,
  técnico rigoroso, usuário apressado) inspecionarem o pacote v1.0,
  reportarem falhas com evidência e severidade, e as falhas reais forem
  corrigidas ou viraram limite declarado, com nota de usabilidade.
- **Evidência exigida:** relatório das personas + correções registradas.
- **Estado: ABERTA.** Nunca rodado neste projeto (depende de 13/14).

### 17 — Demo de um comando
- **Fecha quando:** um único comando, documentado no manual, rodar uma
  demonstração curta e legível (família em ação, um choque, um resgate,
  quem pagou) em tempo razoável, sem rede e sem editar código.
- **Evidência exigida:** comando + saída capturada, cronometrada.
- **Estado: PARCIAL.** `python3 simulator.py --paths N` existe, mas é
  Monte Carlo agregado sem narrativa da família — e com `--paths 20`
  passou de 25 s sem terminar nesta verificação (o padrão do README é
  200). Demo de verdade: rápida, com história e números nomeados.

### 18 — Auditoria de claims e limites
- **Fecha quando:** cada afirmação forte do pacote (spec, manual,
  relatório) estiver rastreada até sua evidência (arquivo/rodada/número)
  ou rebaixada para hipótese/limite — incluindo conferir que nenhum preço
  de moeda foi inventado e que fiat só aparece como termômetro.
- **Evidência exigida:** tabela claim → evidência/limite, com correções
  aplicadas aos documentos.
- **Estado: PARCIAL.** A cultura é boa: as rodadas registram autocorreções
  antes de publicar o número (ex.: escrow 17/12 02:43, régua estável
  17/12 03:13) e declaram "cenário, não evidência" com disciplina. Mas
  auditoria sistemática do pacote nunca foi feita — e o furo dos testes
  (fatia 04) mostra que claim repetida ("exit 0") pode apodrecer sem
  ninguém conferir.

### 19 — Parâmetros versionados
- **Fecha quando:** todos os parâmetros vigentes viverem num único lugar
  versionado (arquivo de parâmetros com data e origem de cada número:
  medido onde, declarado por quem), e os scripts lerem dele em vez de
  recopiar constantes.
- **Evidência exigida:** arquivo de parâmetros + scripts do núcleo lendo
  dele + origem de cada valor.
- **Estado: PARCIAL.** `Params` em `simulator.py` é um começo. Mas as
  âncoras da camada de alarme/tabela (S′=5,59, P=56,32, Q=38×P, spread
  0,366%) estão recopiadadas como constantes hardcoded em dezenas de
  scripts — se um número mudar, os outros ficam velhos em silêncio. Taxas
  herdadas de 13/12 sem remedição (rodada 17/12 04:13 reconhece) são o
  sintoma.

### 20 — Relatório consolidado
- **Fecha quando:** existir um relatório único, em português, que conte o
  projeto inteiro para você: tese, família, números que sustentam,
  gargalos (deriva, adoção), limites, estado por esta régua e próximos
  passos — sem precisar abrir 190 rodadas.
- **Evidência exigida:** o relatório, consistente com spec e auditoria
  (fatias 01 e 18).
- **Estado: ABERTA.** o registro cronológico de rodadas (não publicado) é log de trabalho, não
  relatório consolidado. Nenhum documento conta o todo.

---

## Conta honesta

| Estado | Fatias | Quais |
|---|---|---|
| **Fechadas** | **2** | 03 motor executável, 05 nanocosmo forward íntegro |
| Parciais | 14 | 01, 02, 04, 06, 07, 08, 09, 10, 11, 12, 15, 17, 18, 19 |
| Abertas | 4 | 13 manual, 14 aceitação, 16 clientes ocultos, 20 relatório |

**% v1.0 = 2 ÷ 20 = 10%.**

Você vai estranhar o número diante de 190 rodadas e 197 scripts — e é
exatamente para isso que a régua existe. O trabalho acumulado é enorme,
mas está concentrado em *análise por peça* (fatias parciais fortes: 02,
07, 10, 15 estão a um congelamento/integração de fechar). O que quase não
existe é a camada de *produto verificável*: documento congelado, manual,
aceitação, demo, relatório. A régua não diz que o projeto andou pouco;
diz que ele andou fundo numa direção só. Parciais não contam — se
contassem meio ponto, daria 45%, e esse número seria exatamente o tipo de
inflação que você proibiu.

## Próximo gargalo (em ordem)

1. **Congelar (fatias 01+02+19 juntas):** spec da família + Tabela
   Bitiódica v1 + arquivo único de parâmetros, num ato só. Isso destrava
   10 (quem paga fecha sobre o ledger congelado), 15 (adversarial sobre o
   todo) e 18 (auditoria com alvo fixo). Sem congelar, cada rodada nova
   move o alvo e nenhuma fatia de documento fecha nunca.
2. **Integrar a opção A (fatia 07):** transformar o desenho do alarme em
   máquina de estados no simulador, com teste de corte. É a maior fatia
   técnica aberta e a decisão já é sua desde 15/12 — falta código de
   sistema, não mais análise.
3. **Pré-registrar limiares forward antes de 23/12 (fatia 06):** barato,
   urgente por calendário; o resto da fatia é portão rotulado até
   2027-01-12.
4. **Consertar o rito de testes (fatia 04):** um comando que funciona e
   falha de verdade. Pequeno, e protege todas as outras fatias.
5. **Camada de produto (13→14→17→16→20):** manual, aceitação, demo,
   clientes ocultos, relatório — nessa ordem de dependência.

Limite final, declarado: mesmo a 100% nesta régua, a v1.0 prova um
desenho coerente, executável e atacado localmente — não prova adoção,
liquidez nem estabilidade no mundo. Isso continua sendo pós-v1.0, e
nenhuma fatia acima finge o contrário.
