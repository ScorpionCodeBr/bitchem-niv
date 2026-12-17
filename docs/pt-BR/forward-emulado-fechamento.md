# Forward emulado — fechamento da fatia 06 sem esperar o calendário

> **Nota de publicação (2026-12-17):** documento histórico em português,
> publicado com caminhos ajustados ao repositório e nomes de plataformas
> comerciais genericizados. Status vigente: **100% do desenho, do motor e
> das simulações/adversarial da v1.0 — não é um produto**: adoção = 0, não
> há como guardar dinheiro, e estabilidade/deriva/adoção na vida real não
> foram provadas; leituras de observação pós-v1.0 em 2026-12-23 e
> 2027-01-12. Contagens de testes, arquivos e rodadas no texto são as do
> momento de escrita. Referências a notas de rodada não publicadas estão
> marcadas como tal; o índice do que é público está em `../RESEARCH-LOG.md`.


Sem testnet, mainnet nem
dinheiro real. Fiat só termômetro. Nenhum preço de moeda inventado: BTC
real é a entrada dos choques; o índice NIV emerge do motor; comportamento
dos clientes é o modelado e declarado do nanocosmo.

## 1. Ordem e substituição do critério (2026-12-17 06:40 -03)

o autor do projeto ordenou terminar sem esperar o mundo ("só pesquisa e código"): o
portão de calendário da fatia 06 (30 dias reais vencendo em 2027-01-12)
**sai do denominador da v1.0** e é substituído, para fins de fechamento
da fatia, pelo forward acelerado/emulado pré-registrado abaixo. O forward
real **não é apagado nem fingido**: continua rodando como observação
pós-v1.0, com leitura nos vencimentos já registrados (10 dias em
2026-12-23, 30 dias em 2027-01-12) pelos limiares de
`criterios_forward_v1.md`, que recebe adendo datado desta
substituição. Se a leitura real de 2027-01-12 contradisser a emulação,
vale a leitura real como evidência e a emulação fica registrada como
otimista/pessimista conforme o caso — a substituição muda o denominador,
não a verdade futura.

## 2. Pré-registro (escrito em 2026-12-17 06:41 -03, ANTES de rodar)

Nenhum caminho emulado foi executado antes deste texto. Limiar nenhum
pode ser editado depois de ver resultado para acomodar o desfecho;
correção só como adendo datado valendo para execução futura.

### 2.1 Motores (os reais do projeto, sem parâmetro novo)

- **Motor principal — nanocosmo forward** (`nanocosm_forward.advance`):
  300 clientes da gênese (seed 7), índice NIV 1,0, premium 0, rodadas de
  30 min (48/dia × 30 dias = 1.440 rodadas/caminho), constantes lidas do
  próprio módulo (que as lê de `params_v1.py`). Como `advance()` lê/grava
  o estado vivo do forward real, a emulação roda as **mesmas equações em
  memória** (vetorizadas), sem tocar o estado vivo; a equivalência é
  provada antes da massa comparando 96 rodadas da réplica escalar contra
  `advance()` real com `STATE` redirecionado para arquivo temporário
  (diferença máxima exigida < 1e-9 em índice, premium, riqueza, reserva e
  bad debt). Na massa vetorizada o ruído dos clientes usa RNG próprio com
  seed declarada por caminho — mesma distribuição declarada
  (gaussiano σ do parâmetro vigente), sequência diferente da do forward
  vivo, o que é o ponto de emular muitos futuros.
- **Motor de conferência — `simulator.py` variante tracking**, parâmetros
  de `real_data_backtest.py` (CR 4,0, reserva 0,25, redemption_gain 0,30,
  teto de R 1%/dia, elasticidade de demanda 2,0; demanda com a
  volatilidade padrão declarada do motor), 30 passos diários com os
  mesmos retornos diários de BTC de cada caminho. É conferência cruzada
  de bad debt/cobertura, não o índice pontuado (o preço dele é
  demanda/oferta, outra grandeza).
- **VOL mensurável na emulação:** o índice da VOL é acumulado rodada a
  rodada como Π(1+retorno_VOL) com a fórmula vigente do motor. No forward
  real a série da VOL não existe (auditoria E-forward) e continua "não
  mensurável" lá; aqui ela é mensurável porque a emulação registra tudo.
  Limite declarado já no pré-registro: com beta_VOL=2,2 e beta_NIV=0,10
  na fórmula, razão de absorção alta é em grande parte **embutida nos
  betas assumidos**, não descoberta de mercado — mede coerência da
  fórmula sob choque, não existência de comprador de VOL na crise
  (isso é outra fatia).

### 2.2 Fonte dos choques e rotulagem honesta

- **Bootstrap:** retornos log diários reais de BTC do cache do projeto
  `simulator/btc_real_365d.json` (cache publicado) (agregador público de preços BTC/USD
  diário, coletado por `real_data_backtest.py`; 366 preços,
  2025-12-14 a 2026-12-13, 365 retornos). **Todo esse passado é anterior
  ao marco zero (2026-12-13) e NÃO é evidência do desenho**: entra só
  como distribuição empírica de choques, rotulada como emulação.
  Bootstrap em blocos circulares de 5 dias (preserva agrupamento de
  volatilidade), 6 blocos = 30 dias/caminho, **1.000 caminhos**, seed
  mestra 20261217. Cada retorno diário é dividido em 48 subpassos log
  iguais (caminho intradiário suavizado — subestima cascata intradiária;
  o cenário instantâneo adversário cobre esse buraco). Sensibilidade:
  bootstrap iid (sem blocos), 500 caminhos, só diagnóstico, sem portão.
- **Adversariais determinísticos** (formas de choque declaradas, não
  preços inventados), 20 seeds de ruído de clientes por cenário:
  crash −30%, −50%, −75% em três formas cada — instantâneo no dia 15
  (após 14 dias planos de equilibração das carteiras; instantâneo na
  gênese mede a alocação inicial 100% BTC, não o regime — esse caso sai
  como diagnóstico separado, sem portão), rampa log-linear de 3 dias e
  rampa log-linear de 30 dias; lateral plano (0% por 30 dias) e lateral
  ida-e-volta (+10% em 15 dias, volta a 0 em 15); alta forte +50% e
  +100% instantânea no dia 15 e em rampa de 30 dias. Total 15 cenários
  com portão × 20 seeds = 300 caminhos, mais o diagnóstico
  crash −75% instantâneo na gênese × 20 seeds.

### 2.3 Critérios numéricos (portões)

Bootstrap (1.000 caminhos), herdando os limiares de
`criterios_forward_v1.md` para 30 dias:

| # | Critério | Portão |
|---|---|---|
| B1 | Banda do índice | ≥90% dos caminhos com \|ΔNIV 30d\| ≤ 5% |
| B2 | Bad debt (nanocosmo) | zero (≤1e-9) em 100% dos caminhos |
| B3 | Conservação | resíduo relativo ≤1e-6 em 100% (identidade: riqueza viva + reserva − bad debt = inicial + Σ ganhos) |
| B4 | Cláusula do pior caso | pior ΔNIV > −15% entre caminhos com BTC ≤ −30% (n reportado) e nenhum caminho fora de ±15% |
| B5 | Absorção VOL | mediana da razão \|ΔVOL\|/\|ΔNIV\| ≥ 3 e ≥90% dos caminhos decidíveis (\|ΔNIV\|≥0,10%) com razão ≥3 |
| B6 | Falências | mediana ≤15 clientes (5%) e p95 ≤30 (10%) — falência não é bad debt, é guardrail de contaminação |
| B7 | Conferência `simulator.py` | bad debt zero em ≥99% dos caminhos e contabilidade de oferta exata (resíduo ≤1e-6 relativo) em 100% |

Adversariais (mediana das 20 seeds por cenário, salvo onde dito):

| # | Critério | Portão |
|---|---|---|
| A1 | Bad debt + conservação | zero/exata em todas as 300 execuções |
| A2 | Índice | crash: mediana ΔNIV > −15% (cláusula); lateral: \|mediana\| ≤5%; alta: mediana ≤ +15% |
| A3 | Absorção VOL | mediana da razão ≥3 onde \|ΔNIV\|≥0,10% (lateral isento de portão, reportado) |
| A4 | Falências | mediana ≤30 clientes, exceto crash −75% instantâneo dia 15, onde ≤150 (50%) |

Veredito pré-registrado: **PASSOU** se todos os portões B1–B7 e A1–A4
passarem; **PASSOU COM RESSALVA** se B1–B4 e A1–A2 passarem e alguma
falha ficar restrita a B5/B6/B7/A3/A4 (ressalva nomeada); **REPROVOU**
se qualquer de B1–B4/A1/A2 falhar. PASSOU fecha a fatia 06 na régua
nova; PASSOU COM RESSALVA fecha com a ressalva escrita ao lado (quem
conta o % é o integrador, com a ressalva visível); REPROVOU não fecha e
o mecanismo volta para correção com antes/depois.

### 2.4 O que isto não prova (declarado antes)

Emulação não é o forward real: não prova adoção, demanda real, liquidez,
comprador de VOL em crise, nem estabilidade de década (deriva é a fatia
08). O bootstrap herda o regime do ano amostrado (BTC caiu de ~US$ 90 mil
a ~US$ 48 mil no cache, termômetro) — distribuição de choque de um ano
de baixa, não lei da natureza. Clientes, utilidades, betas e alavancagens
são hipóteses declaradas do desenho. O que a emulação prova, se passar:
sob 1.000 futuros de 30 dias sorteados dos choques reais observados e
sob crashes declarados até −75%, o mecanismo como codificado mantém o
índice na banda prometida, sem bad debt e com conservação exata — a
mesma afirmação que o critério de calendário faria sobre **um** caminho,
feita sobre a distribuição, sem esperar 2027.

## 3. Execução e resultados

(preenchido após rodar `simulator/forward_emulado.py`, sem editar
a seção 2)

Executado em 2026-12-17 (manhã -03) com `simulator/forward_emulado.py`
(seeds fixas; saída completa em
`state/simulator_state/forward_emulado_2026-12-17.json` (saída local, não publicada), parciais
em `state/simulator_state/forward_emulado_parciais/` — a execução
única longa foi morta pelo ambiente e rodou em partes com checkpoint,
mesmas seeds/lotes/portões). Equivalência réplica × `advance()` real:
maior diferença 5,7e-13 em 96 rodadas. Estado vivo do forward real não
foi tocado (rodada 198, índice 0,9862, como no início). Suíte:
`run_tests.py` 58/58, incluindo 3 testes novos do forward emulado.

### Bootstrap em blocos — 1.000 caminhos de 30 dias

BTC 30d: mediana −4,88%, pior −49,84%, melhor +42,53%; 31 caminhos com
BTC ≤ −30%. NIV 30d: mediana **−0,69%**, p5 −2,44%, p95 +0,78%, pior
**−4,59%** (justamente o caminho de BTC −49,84%), melhor +2,14%.
**100,0% dos caminhos dentro da banda ±5%** (portão B1 pedia ≥90%).
Bad debt máximo **0** em todos (B2), conservação relativa máxima
1,0e-15 (B3), nenhum caminho fora de ±15% e pior NIV com BTC ≤ −30% em
−4,59% (B4). Falências: mediana 0, p95 0, máximo 0 (B6). VOL: Δ mediana
−11,56%, razão |ΔVOL|/|ΔNIV| mediana **20,95**, 98,1% dos 929 caminhos
decidíveis com razão ≥3 (B5) — com a ressalva pré-registrada de que a
razão é em grande parte embutida nos betas assumidos (2,2 vs 0,10).
Conferência `simulator.py`: bad debt em **0/1.000**, cobertura mínima
mediana 3,90, pior 2,99, Δpreço mediana +0,18% (B7). Sensibilidade iid
(500 caminhos, sem portão): banda ±5% em 100,0%, pior −3,81%, bad debt
0, falências 0 — o resultado não depende do bloco de 5 dias.

### Adversariais — 15 cenários × 20 seeds (medianas)

Índice (A2 passou em todos): crash −30% → NIV −1,86% a −2,67% conforme a
forma; crash −50% → −3,25% a −4,81%; crash −75% → −5,05%
(instantâneo dia 15), −6,04% (rampa 3d), −9,06% (rampa 30d) — sempre
acima da cláusula de −15%, mas fora da banda ±5% no −75%, como a
cláusula previa para estresse. Lateral plano −0,36%, ida-e-volta
−0,63%. Alta +50% → +2,34%/+2,70%; alta +100% → +4,30%/+5,70% (abaixo
do teto +15%). Absorção VOL (A3 passou): razões medianas de 10,5 a 82,2
nos cenários com portão. Conferência `simulator.py`: bad debt 0 em
todos os cenários, cobertura mínima mediana ≥3,00 até no crash −75%.

**Onde reprovou — A1 e A4, só no crash −75%:**

- **A1 (bad debt zero em todas): REPROVOU.** No crash −75% instantâneo
  no dia 15, bad debt de **2,46 unidades** (0,28% da riqueza inicial de
  893,19) nas 20/20 seeds. Causa identificada: os 37 especuladores
  (alavancagem 1,8× sobre a carteira inteira, sem liquidação/margin
  stop intradiário no modelo) cruzam riqueza negativa numa única rodada
  de −75% BTC / −90% VOL. Nas rampas de 3 e 30 dias o bad debt é zero —
  a falência chega antes do negativo quando há tempo de rebalancear. O
  diagnóstico sem portão (crash −75% instantâneo na gênese, carteiras
  100% BTC) é pior: bad debt 23,8, 75 falências — mede a alocação
  inicial, como declarado.
- **A4 (falências): REPROVOU.** Crash −75% nas três formas faliu
  exatamente **37 clientes** (12,3%, todos os especuladores) — acima do
  guardrail de 30 nas rampas (a exceção de 150 valia só para o
  instantâneo). Nenhum outro cenário faliu ninguém; no bootstrap,
  ninguém faliu em 1.000 caminhos. Falência não é bad debt pelo
  critério original, mas o portão pré-registrado era 30 e 37 > 30:
  registra-se a reprovação sem reescrever o limiar.

### Veredito

**REPROVOU** pelos portões pré-registrados (B1–B7, A2, A3 passaram;
A1 e A4 reprovaram). Pelo pré-registro, a fatia 06 **não fecha** com
este resultado — e nenhum limiar foi movido depois de ver o número. O
que a emulação provou é forte onde importa para o critério original de
30 dias (banda, zero bad debt e conservação em 1.000 futuros sorteados
dos choques reais, incluindo 31 caminhos de BTC ≤ −30%); o que ela
expôs é um buraco real e localizado do modelo/mecanismo: **alavancagem
sem liquidação antes do zero** — um choque instantâneo extremo gera bad
debt pequeno mas não-zero, e a classe especuladora inteira fali num
−75%.

Correção candidata (decisão do integrador/o autor do projeto, não aplicada aqui
porque mudar o motor no meio da pontuação invalidaria o antes/depois e
o forward real vive sob os parâmetros congelados): liquidação/margin
stop que zera a posição alavancada antes da riqueza negativa (perda
limitada ao capital, resto absorvido pela reserva como já ocorre com
resto positivo), e/ou teto de alavancagem efetiva por beta da carteira.
Com a correção, re-rodar este mesmo protocolo com adendo datado de
pré-registro (mesmos portões) e mostrar o antes/depois — custo de
execução conhecido, ~10 min de CPU em partes. Alternativa honesta se a
correção for recusada: fechar a fatia declarando o limite "bad debt
não-zero sob crash instantâneo de −75% em 30 min" como limite pós-v1.0
nomeado — mas isso é decisão do autor do projeto sobre o denominador, não
reinterpretação deste veredito.

### Limites da emulação (além dos da seção 2.4)

- Retorno diário dividido em 48 subpassos iguais suaviza o intradiário
  no bootstrap; o instantâneo adversário compensa, mas entre os dois há
  formas de cascata não amostradas (ex.: −30% em 1 hora com demanda
  fugindo junto — demanda aqui não foge, utilidades são estáticas).
- Clientes não têm momentum nem pânico no `advance()`; pesos-alvo quase
  não dependem do caminho, por isso as medianas adversariais variam
  pouco entre seeds — a dispersão real de comportamento é maior que a
  do modelo.
- A razão de absorção da VOL mede a fórmula (betas assumidos), não
  comprador de VOL em crise; lateral ida-e-volta deu razão 1,96
  (isento de portão, reportado) porque a VOL só pagou o fee-drag de
  −1,2% enquanto o NIV derivou −0,63%.
- O ano amostrado foi de baixa (BTC ~US$ 90 mil → ~US$ 48 mil,
  termômetro): o bootstrap é pessimista em deriva e pode ser otimista
  em volatilidade de regime de alta/manias.
- `simulator.py` de conferência tem demanda com volatilidade padrão
  declarada e clamps internos; bad debt zero lá é conferência cruzada,
  não prova independente.

## 4. Correção margin stop e re-execução (2026-12-17 07:05 -03)

A seção 3 e o veredito REPROVOU ficam como registro; nada acima foi
reescrito. Esta seção aplica a correção candidata registrada lá e
re-roda o **mesmo** protocolo pré-registrado (seção 2), mesmos
portões B1–B7/A1–A4, mesmas seeds. Adendos datados também em
`criterios_forward_v1.md` e `SPEC-v1.md`.

### 4.1 A correção (desenho, não limiar)

Aplicada ao motor real (`nanocosm_forward.advance`) e à réplica
vetorizada/escalar (`forward_emulado.py`), equivalência provada de
novo (maior diferença 6,8e-13 em 96 rodadas; teste novo de
equivalência também no caminho do crash com liquidação):

- **Antes:** alavancagem = multiplicador sobre o wealth corrente a
  cada rodada, sem dívida e sem liquidação. Quem caía realavancava
  automaticamente sobre o wealth menor, e um salto único cruzava o
  zero: bad debt 2,46 no crash −75% instantâneo, 37 falências nas
  três formas.
- **Depois:** posição alavancada tem **dívida de margem nominal
  fixa** (`margin_debt` = (alavancagem−1)×wealth na abertura;
  exposição = wealth + dívida; ganho = exposição × retorno da
  carteira). A dívida só sobe (realavanca lucros até o múltiplo da
  personalidade: especulador 1,8×, tomador 1,4×, maximalista 1,2×)
  e nunca desce sozinha na queda — é aí que o CR = exposição/dívida
  cai. Abaixo de **CR = 1,5** (`cr_liquidacao` da fatia 12, reusado
  sem número novo) a posição **fecha inteira ao longo do caminho da
  rodada**, no toque do gatilho: equity pré-bônus =
  (CR−1)×dívida = 0,5×dívida, **bônus de 10% da dívida**
  (`bonus_liquidacao`, fatia 12) vai à reserva, sobra
  0,4×dívida de equity (especulador: 0,32×initial) e o cliente
  fica **desalavancado em NIV** até wealth ≥ initial (margem
  restaurada; parâmetro novo `margin_stop_reentrada_fracao_inicial`
  = 1,0 em `params_v1.py`), quando pode realavancar. Falência
  continua existindo pelo limiar de 15% do initial (ex.: liquidado
  com equity residual abaixo dele fali, resíduo à reserva), e bad
  debt continua registrado explicitamente se alguém já entrar
  insolvente — o livro não foi apagado, o cruzamento do zero é que
  deixou de acontecer ao longo do caminho.
- **Por que fechamento total e não gradual:** liquidar gradual
  mantendo CR = 1,5 (geometria do cofre da fatia 12, que protege o
  sênior) deixa alavancagem efetiva de 3× no gatilho e o equity da
  conta de margem morre como f³ na rampa — falência em massa de
  novo. Mesmo CR e mesmo bônus da fatia 12; geometria diferente
  porque o protegido é outro. Teto de alavancagem sozinho também
  não bastava: impediria o negativo no salto, mas na rampa de
  −75% o wealth realavancado a cada rodada continuaria cruzando os
  15% do initial (era o A4).
- **Limite declarado da correção:** a execução supõe caminho
  contínuo dentro da rodada de 30 min (grade pré-assinada da fatia
  12). Um gap sem liquidez através do gatilho — preço saltando de
  CR > 1,5 para equity negativo sem execução intermediária — ainda
  geraria bad debt, registrado como tal. A emulação prova o
  mecanismo sob execução no gatilho; não prova liquidez de
  liquidação em crise real (comprador do colateral continua sendo
  outra fatia/limite pós-v1.0, como na seção 2.4).

### 4.2 Efeito no forward real (rodada 198)

O estado vivo segue na **rodada 198** (índice 0,9862), pontuado
pelo desenho antigo até aqui — passado não reconstruído nem
repontuado. Na próxima rodada o motor adota a regra: dívida
inicial de cada cliente = (alavancagem−1)×wealth corrente,
marcador `margin_stop.adopted_at_round = 198` gravado no estado, e
a contagem do desenho novo corre declarada daí em diante. As
leituras pós-v1.0 de 2026-12-23 (10 dias) e 2027-01-12 (30 dias)
devem reportar os dois trechos separados (gênese→198 desenho
antigo; 198→vencimento desenho novo), sem misturar vereditos.

### 4.3 Re-execução completa — antes/depois por portão

Mesmas seeds e lotes da primeira execução, em partes com
checkpoint (parciais em
`state/simulator_state/forward_emulado_parciais_margin_stop/`,
saída em `forward_emulado_2026-12-17_margin-stop.json`; o JSON da
primeira execução não foi sobrescrito). Suíte `run_tests.py`
**62/62** (eram 58/58; testes novos de margin stop, insolvência
pré-existente, reentrada, equivalência com liquidação e regressão
A1/A4; snapshot dourado recapturado com changelog datado, porque a
mudança de desenho é intencional).

Bootstrap 1.000 caminhos: praticamente idêntico ao antes — NIV
mediana −0,69%, pior −4,59% (caminho de BTC −49,84%), **100,0% na
banda ±5%**, bad debt máximo 0, conservação relativa máxima
7,6e-16, falências mediana/p95/máximo 0/0/0, VOL razão mediana
20,95 com 98,1% dos decidíveis ≥3 (ressalva dos betas embutidos
continua), conferência `simulator.py` bad debt 0/1.000. O que
mudou por dentro: liquidações mediana 0, máximo 37 por caminho,
em 26/1.000 caminhos (956 liquidações no total; caminhos ruins
agora liquidam os especuladores em vez de deixá-los sangrar
alavancados; ninguém faliu). Sensibilidade iid
500: banda 100,0%, pior −3,81%, bad debt 0, falências 0.

Adversariais 15 × 20 seeds: índice e VOL iguais aos de antes na
precisão reportada (a fórmula do índice não mudou; premium quase
não se move) — crash −75% NIV −5,05% (instantâneo), −6,04%
(rampa 3d), −9,06% (rampa 30d), acima da cláusula de −15%. O que
mudou é exatamente onde reprovava:

| Cenário | Antes | Depois |
|---|---|---|
| crash −75% instantâneo dia 15 | bad debt **2,46**, falências **37** | bad debt **0**, falências **0**, liquidações 37 |
| crash −75% rampa 3d | bad debt 0, falências **37** | bad debt 0, falências **0**, liquidações 37 |
| crash −75% rampa 30d | bad debt 0, falências **37** | bad debt 0, falências **0**, liquidações 37 |
| crash −50% (3 formas) | falências 0, sem liquidação (não existia) | falências 0, liquidações 37 (especuladores fecham e sobrevivem em NIV) |
| diagnóstico gênese −75% instantâneo (sem portão) | bad debt **23,8**, falências **75** | bad debt **0**, falências **0**, liquidações 75 |

| Portão | Antes | Depois |
|---|---|---|
| B1 banda ±5% ≥90% | PASSOU (100,0%) | PASSOU (100,0%) |
| B2 bad debt zero bootstrap | PASSOU | PASSOU |
| B3 conservação ≤1e-6 | PASSOU (1,0e-15) | PASSOU (7,6e-16) |
| B4 cláusula pior caso | PASSOU (−4,59%) | PASSOU (−4,59%) |
| B5 absorção VOL ≥3 | PASSOU (20,95; 98,1%) | PASSOU (20,95; 98,1%) |
| B6 falências bootstrap | PASSOU (0/0) | PASSOU (0/0) |
| B7 conferência simulator.py | PASSOU (0/1.000) | PASSOU (0/1.000) |
| A1 bad debt zero adversariais | **REPROVOU** (2,46) | **PASSOU** (0 em 300/300) |
| A2 índice adversariais | PASSOU | PASSOU |
| A3 absorção VOL adversariais | PASSOU | PASSOU |
| A4 falências ≤30 (150 no instantâneo −75%) | **REPROVOU** (37 nas rampas) | **PASSOU** (0 em todos) |

### 4.4 Veredito da re-execução

**PASSOU** — todos os portões B1–B7 e A1–A4, sem limiar movido e
sem reescrever o REPROVOU da primeira execução, que continua
válido para o desenho antigo. Pelo pré-registro da seção 2.3,
PASSOU fecha a fatia 06 na régua nova (quem conta o % é o
integrador). O que a correção provou e o que não provou: sob os
mesmos 1.000 futuros e crashes declarados até −75%, a conta de
margem com liquidação a CR = 1,5 não gera bad debt nem falência em
massa — o buraco era do modelo de alavancagem, não da banda do
índice. Continuam valendo todos os limites das seções 2.4 e 3
(emulação não é adoção/liquidez real; razão da VOL em grande parte
embutida nos betas; ano amostrado de baixa) mais o limite novo
declarado em 4.1 (execução no gatilho supõe caminho contínuo e
comprador do colateral; gap sem liquidez ainda é bad debt
registrado, não escondido). O forward real segue como observação
pós-v1.0 com os dois trechos de desenho declarados (4.2); se a
leitura real de 2027-01-12 contradisser a emulação, vale a leitura
real.
