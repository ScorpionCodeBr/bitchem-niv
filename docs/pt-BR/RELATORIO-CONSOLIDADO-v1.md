# BitChem / NIV — Relatório consolidado v1

> **Nota de publicação (2026-12-17):** documento histórico em português,
> publicado com caminhos ajustados ao repositório e nomes de plataformas
> comerciais genericizados. Status vigente: **100% do desenho, do motor e
> das simulações/adversarial da v1.0 — não é um produto**: adoção = 0, não
> há como guardar dinheiro, e estabilidade/deriva/adoção na vida real não
> foram provadas; leituras de observação pós-v1.0 em 2026-12-23 e
> 2027-01-12. Contagens de testes, arquivos e rodadas no texto são as do
> momento de escrita. Referências a notas de rodada não publicadas estão
> marcadas como tal; o índice do que é público está em `../RESEARCH-LOG.md`.


**Data:** 2026-12-17. **Estado:** pesquisa — não há testnet, mainnet,
piloto com pessoas nem dinheiro real
(`SPEC-v1.md`, cabeçalho; `MANUAL.md`, abertura). Este relatório é a
fatia 20 da régua v1.0 (`A-regua-v1.md`,
fatia 20): contar o projeto inteiro sem exigir abrir as
190 rodadas registradas até o burst hard
(`A-regua-v1.md`, inventário).

> **Em uma frase:** há um desenho coerente, executável e atacado
> localmente de uma unidade de conta sobrecolateralizada em BTC, sem
> derivar de fiat — cuja conta de quem paga fecha num ponto estreito,
> cuja crise severa rápida corta o sênior por regra declarada, e cujos
> dois gargalos reais (deriva sem âncora e adoção como unidade de
> conta) seguem abertos e quantificados, não resolvidos
> (`SPEC-v1.md`, registro de congelamento e emenda v1.1).

**Onde o projeto está, em número:** 100% da v1.0 — 20 de 20 fatias
fechadas (01-05, 07, 09-20; a 20 é este relatório, fechada na nota
do integrador ao final); 06 fechada por forward emulado pré-registrado e 08 por denominação rolante com reajuste trimestral a par [fechamento 2026-12-17, ordem do autor do projeto de terminar sem esperar o mundo; forward real vira observação pós-v1.0 com leituras em 2026-12-23 e 2027-01-12]
(nota da rodada de 2026-12-17 05:52, não publicada).
Parcial não conta como fechada nem meio ponto: a % é fatias fechadas
÷ 20 (`A-regua-v1.md`, regras da régua). [Regra mudada por ordem do autor do projeto em 2026-12-17 07:18 -03: o portão forward de 30 dias saiu do
denominador da v1.0; a observação com dados reais de mercado continua
daqui para frente como acompanhamento pós-v1.0, com leituras em
2026-12-23 (10 dias) e 2027-01-12 (30 dias) reportadas como observação,
não como portão. O 100% de hoje prova desenho + motor + simulação/
adversarial/clientes ocultos; NÃO prova 30 dias reais decorridos.]

---

## 1. A tese e a distinção central

O pedido original, em 2026-12-13, foi uma criptomoeda verdadeiramente
independente: não conversível em fiat, reserva de valor e unidade de
conta, com estabilidade comparável à de moedas fortes como dólar,
euro e franco suíço — sem derivar delas. O BitChem é o laboratório
(a Tabela Bitiódica a partir do bitcoin); a NIV, o Nivônio (Nv), é o
elemento nº 1 (`SPEC-v1.md`, "O que você está lendo").

Três regras não negociáveis, do autor do projeto desde 2026-12-13
(`SPEC-v1.md`; `MANUAL.md`, seção 1):

1. **Fiat é só termômetro.** Dólar/euro/franco aparecem apenas como
   índice de comparação — "medido com a régua do dólar, variou X".
   Nunca alvo, lastro ou resgate. Não há peg cambial nem cesta como
   meta. A auditoria de claims conferiu: sem peg escondido
   (`SPEC-v1.md`, emenda v1.1, item 4).
2. **Nenhum preço de moeda é inventado.** Inventam-se parâmetros e
   teses; o preço emergiria do BTC real e de comportamento de pessoas
   reais — que ainda não existem neste sistema. Gênese declarada:
   **1 NIV = 2.000 sats**; preço primário em BTC/satoshis
   (`params_v1.py`, `genesis_sats_por_niv`). Nenhuma moeda da família
   tem comprador hoje: demanda é hipótese declarada, e a pergunta de
   cada rodada é quem compraria, por quê e a que preço
   (`MANUAL.md`, abertura).
3. **Marco zero forward.** O projeto começou em 2026-12-13; o passado
   do BTC não é evidência e não há backtest histórico valendo como
   prova. Cenários de estresse ("e se cair 50%?") são hipótese
   declarada, ancorada no preço real atual, nunca prova histórica
   (`SPEC-v1.md`, regra 3).

Um cuidado que atravessa tudo: **lastro em BTC não é peg em BTC.**
Emite-se contra BTC travado e resgata-se em BTC, mas R (BTC por moeda
no resgate) flutua devagar. Se R fosse fixo, a NIV seria só um recibo
de bitcoin e sacudiria junto com ele (`MANUAL.md`, seção 1).

A frase da família, no padrão que você aprovou: **LIV guarda, VOX
fala, ARK sobrevive, NIV nivela** (`MANUAL.md`, seção 8).

## 2. A família: a Tabela Bitiódica v1

A brincadeira séria: cada "elemento" tem massa (razão de colateral,
CR), carga (senioridade — quem apanha primeiro), spin (velocidade de
circulação/resgate), meia-vida (vencimento) e estabilidade
(volatilidade medida) (`SPEC-v1.md`, elementos da família v1). O
núcleo v1 congelado em 2026-12-17 é **BTC / NIV / VOL / sNIV / bNIV /
NIV-g / Kc** (`SPEC-v1.md`, Tabela Bitiódica v1 congelada;
`params_v1.py`, `ELEMENTOS_V1`):

| Elemento | Função | Massa (CR) | Carga | Spin | Meia-vida | Quem paga / perde primeiro |
|---|---|---|---|---|---|---|
| **BTC** | Lastro e "vácuo" do sistema: tudo nasce travando bitcoin e resgata em bitcoin | — | 0 | imediato | — | Ninguém dentro do sistema; o preço vem de fora |
| **NIV (Nv)** | Unidade de conta e reserva sênior — a moeda calma | 1,5 | +1 (sênior) | resgate ~1 dia | perpétua | Equity de quem cunha + spread/demurrage |
| **VOL** | Colchão que morre primeiro (tranche júnior absorvedora) | 0,25 | −1 (júnior) | ~30 dias | perpétua, decai | Detentor da VOL |
| **sNIV** | Poupança travada com rendimento | 1,5 | +1 | ~30 dias | 30 dias | Taxa do tomador (spread) |
| **bNIV** | Título de contração: trava capital antes, compra desconto na crise | 1,5 | 0 | ~90 dias | 90 dias | Detentor (trava capital) |
| **NIV-g** | Isótopo de pagamento: transferir instantâneo, resgatar capado | 1,5 | +1 | transferência instantânea; resgate capado (ψ) | perpétua | LSP com capital próprio contra BTC; hub não-custodial |
| **Kc** | Compromisso pré-crash negociável e termômetro público do custo da proteção | colateral BTC travado | 0 | 30 dias, quantidade flutuante | 30 dias | Orçamento fixo de 0,208% de Q/ano |

(Fonte da tabela: `SPEC-v1.md`, elementos da família v1; mesmos
números em `params_v1.py`, `ELEMENTOS_V1`.)

Notas que você precisa ter junto da tabela, sem maquiagem:

- **Todos os betas ao BTC são ≥ 0** (BTC 1,00; NIV/sNIV/NIV-g 0,10;
  bNIV 0,05; VOL 2,20). Não há antipartícula interna que ganhe quando
  o BTC cai: a absorção é por morte ordenada (VOL primeiro), não por
  hedge. A peça de beta negativo (INV) ficou fora da v1 porque a rota
  viável é perpétuo inverso em venue externa — dependência de fora,
  pós-v1.0 por desenho ("só pesquisa e código") (`SPEC-v1.md`, notas da
  tabela e "O que ficou fora da v1"). E os betas são **coeficientes
  assumidos do modelo do nanocosmo, não derivados nem conservantes**
  — o pool a CR 1,5 implicaria β 0,80 ≠ 1,00 (`SPEC-v1.md`, emenda
  v1.1, item 4).
- **Kc não é fonte de capital.** A preço justo ele nasce negativo
  como investimento; o que ele faz é revelar o subsídio que o escrow
  escondia e publicar o custo da proteção. Orçamento fixo, quantidade
  flutuante: a cobertura cai de 2,34% de Q em calma (σ 49%) para
  0,23% de Q a σ 100% — proteção pró-cíclica declarada, nunca pilar
  de solvência (`SPEC-v1.md`, notas da tabela).
  [Adendo 2026-12-17: o tampão do Kc é 0,378% de Q
  (`params_v1.py`, `kc_tampao_90d_sigma100`; reconciliado em
  2026-12-17 06:12 sob o orçamento vigente de 0,208% de Q/ano,
  substituindo 0,3654% de Q do orçamento antigo, que ainda constava
  em `alocacao_residuo.py` — propagação corrigida na rodada hard
  06:32). Em linguagem simples: é uma reserva guardada aos poucos
  para aguentar 90 dias de pânico (σ 100%) — estoque-alvo de
  reserva, não cobertura instantânea nem custo anual. Encher esse
  tampão com o resíduo inteiro leva ~8,8 anos calmos na rota barata
  a Q=38×P (8,71 anos com o resíduo preciso de 0,0434% de Q/ano;
  a Q=100×P, 3,48 anos inteiro e 6,95 com metade —
  `alocacao_residuo.py`). Nenhuma fatia muda de veredito.]
- **NIV-g separa spin de transferência de spin de resgate.**
  Transferir é instantâneo e ilimitado por canal/netting; resgatar é
  capado, com fila. O canal é financiado por LSP com capital próprio
  cunhando contra BTC (0,0093% de Q/ano na régua de BTC emprestado;
  0,114% de Q/ano na régua estável), com hub não-custodial de janela
  de 1h — hub custodial único reprovou (`SPEC-v1.md`, notas da
  tabela). Mas o teto ψ do resgate **não tem número adotado**: o
  "desconto pequeno e honesto" da fila é hipótese até ψ ter número e
  simulação (`params_v1.py`, `PARAMETROS_AUSENTES_V1`;
  `SPEC-v1.md`, adendo do integrador).
- **Resgate da VOL só do excedente** acima da espessura-alvo do
  colchão. Resgate instantâneo do pool da VOL reprovou em teste: a
  fuga da VOL contamina a NIV. Colchão que pode fugir na crise não é
  colchão (`SPEC-v1.md`, regras de resgate; `MANUAL.md`, seção 2).
- **Cunhagem e liquidação.** NIV nasce contra BTC travado a **CR =
  1,5** (1,5 de valor em BTC por unidade emitida). Abaixo de CR = 1,5,
  liquidação gradual por grade pré-assinada a frio: espaçamento de
  2% em R, 16 transações por cofre, bônus de liquidação de 10%;
  custódia limiar das transações pré-assinadas (2 conjuntos 3-de-5
  diversos, heartbeat anual, recuperação 2-de-3 separada), chave
  nunca online. A ordem de perda (waterfall) é: equity do cunhador →
  reserva → VOL (morte ordenada) → haircut do sênior (`SPEC-v1.md`,
  regras de cunhagem/resgate/contração/liquidação).
- **Operadores — o alarme, opção A (decisão do autor do projeto de 2026-12-15).**
  Identidade persistente + stake travado cortável por prova externa
  de controle comum + teto de grupo **k = 7**, com M = 21 operadores.
  Stake S′ = 5,59 unidades, franquia X = S, caução do acusador C ~ S,
  recompensa ao delator b = 0,25 do corte, apelação por 2/3 (N = 45);
  pool cortável P = 56,32 unidades. A detecção estatística de
  controle comum foi medida ineficaz — por isso a prova é externa,
  não estatística (`SPEC-v1.md`, regras, item operadores). Ressalva
  declarada: a apelação N = 45 exige jurado externo financiado, sem
  pagador no ledger; sem júri financiado, vale a prova
  autoautenticável (`SPEC-v1.md`, emenda v1.1, item 4).

Ficaram fora da v1, com motivo registrado: INV (venue externa),
isótopos NIV-c/NIV-p (função ficou com bNIV/Kc nesta versão), escrow
sem saque (não existe sem covenant no BTC — semeadura, se existir, é
empréstimo precificado, nunca escrow fingido) e hub/semeadura
custodiais (reprovados: stake fixo não escala; roubável = inventário
inteiro) (`SPEC-v1.md`, "O que ficou fora da v1").

## 3. Quem paga a estabilidade

Estabilidade não é grátis. Dito sem rodeio, quem financia é **a
demanda pela própria estabilidade**: o tomador pagando spread para
cunhar e o detentor aceitando rendimento baixo para ficar na unidade
calma. Não é a VOL (ela absorve choque, não paga a conta do dia a
dia) e não é rendimento do colateral (`SPEC-v1.md`, "Quem paga a
estabilidade"; `MANUAL.md`, seção 4). Com a ressalva da auditoria:
essa frase vale como condição quantificada para tomador/sNIV — 1 de 4
papéis; VOL, equity do cunhador e LSP não têm condição de demanda
medida (`SPEC-v1.md`, adendo do integrador).

Os termos, traduzidos: **Q** é o tamanho total do sistema
(em unidades do modelo); **P** é o pool cortável dos operadores,
P = 56,32 unidades; **spread** é a diferença retida entre o que o
tomador paga e o que a poupança (sNIV) recebe — é ela que paga as
contas; **demurrage** é a taxinha sobre saldo parado, com teto
declarado aceitável de 0,1% por horizonte (`MANUAL.md`, seção 4).

**Escala mínima: Q = 38 × P** para o demurrage ficar ≤ 0,1% por
horizonte. Abaixo disso, o custo fixo dos operadores não dilui e o
bootstrap não fecha sem subsídio declarado — a Q = P, o demurrage
necessário seria 3,80%/horizonte contra teto de 0,10%. A v1 declara a
escala mínima em vez de fingir bootstrap grátis; quem financiaria o
começo abaixo dela é pergunta aberta (`SPEC-v1.md`, ledger e buraco
nº 2; `MANUAL.md`, seção 7). A conta derivada é Q = 38 × 56,32 =
2.140,16 unidades; o valor de referência herdado, 2.142 (≈38,03 × P),
difere por arredondamento herdado, registrado como tal
(`params_v1.py`, `escala_minima_q_sobre_p`).

A conta congelada a Q = 38 × P, em % de Q/ano (`SPEC-v1.md`, ledger
congelado):

| Linha | Rota barata (canal pela régua de BTC emprestado) | Régua estável (canal mais caro) |
|---|---|---|
| Spread retido (cenário sNIV) | **0,366** | **0,366** |
| Custo total (operadores + hub + Kc 0,208 + canal) | **0,323** | **0,427** |
| Resíduo | **+0,043** (sobra pouco) | negativo (spread só cobre de Q ≈ 91 × P) |
| Piso permanente (Q → ∞) | **0,217** | **0,322** |

Ou seja: **a conta fecha num ponto, na rota barata, com resíduo de
+0,043% de Q/ano** — e mesmo com Q infinito sobra um custo que não
dilui (Kc, canal): a calma tem preço mínimo para sempre
(`MANUAL.md`, seção 4). O ledger completo, com pagador nomeado por
linha e conservação verificada por assert, está em
`adocao_pagador_v1.py` (rodada 2026-12-17 05:52).

**A condição escondida atrás do spread.** O spread de 0,366% de Q/ano
exige share emprestado de 30,8% de Q no cenário de mercado-cheio
(30,76% para o spread-alvo). A condição simultânea de adoção a
Q = 38 × P, mercado-cheio, é: **share emprestado ≥ 27,11% de Q**
(para cobrir o custo), depósito sNIV ≥ 54,22% de Q e float NIV-g de
3% de Q do LSP. Se o sNIV precisar pagar a régua estável de 3,8%/ano
para atrair gente, o share exigido (54,6%) é impossível a 50% de
utilização — e, com o canal também na régua estável, a partição
estoura para 130,6% de Q (`SPEC-v1.md`, ledger e emenda v1.1 item 2;
rodada 2026-12-17 05:52). Sensibilidade declarada: se o retido cair de
1,19 pp para 0,60 pp, o share exigido sobe de 30,8% para 61% de Q
(`SPEC-v1.md`, adendo do integrador). O spread é ainda pró-cíclico
(`SPEC-v1.md`, emenda v1.1, item 2).

E um custo que não cabe: **âncora on-chain mensal a Q = 38 × P custa
0,210% de Q/ano e não cabe no resíduo** (cabem 2,47 transações/ano;
mensal pede Q ≥ 80,6 × P na rota barata). Âncora rara é a regra nesta
escala, não otimização (`SPEC-v1.md`, emenda v1.1, item 2).

Tradução honesta: **a conta fecha no papel sob uma condição de
demanda que ninguém mediu.** Demanda real não foi medida; o que
existe é condição quantificada + limite declarado. Nunca leia isso
como "vai adotar" (`MANUAL.md`, seção 4).

## 4. Crise e liquidação: o que acontece quando o BTC desaba

Cenário hipotético declarado, família inteira, VOL sem comprador na
crise, waterfall reserva → VOL → Kc/bNIV auxiliares → haircut sênior,
conservação por assert (`crise_integrada.py`; `SPEC-v1.md`, emenda
v1.1 item 1; rodada 2026-12-17 05:52):

| Cenário declarado | Bad debt | Leitura |
|---|---|---|
| **−50% rápido** | **6,50% de Q com reserva de 25% de Q nunca acumulada; 19,00% sem ela** (haircut de 7,6% da face restante, com reserva) | O colchão não basta; o sênior é cortado |
| **−75% rápido** | **49,60% de Q** (haircut de 57,7%) | Metade do sistema vira perda do sênior |
| Lento (qualquer um) | zero | Mas só desalavancando: liquida 93–94% da face — encolher não é estabilidade |

**Regra v1.1 declarada: haircut sênior em crash severo rápido é
regra, não acidente.** Zero bad debt a −50%/−75% rápido exigiria CR
inicial de ≈1,63/≈3,66, o que cobraria capital da adoção
(`SPEC-v1.md`, emenda v1.1, item 1). Dois detalhes que a auditoria
obrigou a declarar:

- **Buffer zero:** cunhar a CR 1,5 sendo 1,5 também o limiar de
  liquidação significa que qualquer queda liquida. Uma queda de 10%
  liquida 37,5% da dívida e paga bônus de 3,75% de Q — 87× o resíduo
  anual. Esse custo de liquidação está fora do ledger anual, pago
  pelo equity/VOL (`SPEC-v1.md`, emenda v1.1, item 1).
- **A demo a 400% não é o desenho.** Na demonstração de um comando
  (`hard_demo.py`), um choque de −50% é absorvido inteiro pela VOL
  com haircut 0 — mas ali o pool tem cobertura de 400%, um colchão
  grosso para a tranche ficar visível. No desenho real (CR 1,5),
  −50% sem liquidação a tempo é haircut de 25% antes da cascata, e
  6,50% de Q de bad debt depois dela com a reserva de 25% nunca
  acumulada (19,00% sem ela; item seguinte). Não leve o número da demo para
  o desenho (`MANUAL.md`, seção 6; `SPEC-v1.md`, emenda v1.1 item 1).
- **A reserva de 25% de Q foi hipótese de cenário**, sem tamanho nem
  fonte de financiamento congelados no ledger. Sem ela, o bad debt a
  −50% rápido sobe de 6,50% para 19,00% de Q. Tamanho e fonte da
  reserva seguem limite aberto declarado (`SPEC-v1.md`, adendo do
  integrador; rodada 2026-12-17 05:52).

## 5. O forward: o que o tempo real já mostrou (e o que não prova)

O nanocosmo forward roda desde a gênese de 2026-12-13: 300 clientes
fictícios com caixa individual, avançando só pelo retorno real do BTC
desde a rodada anterior, com conservação verificada e falência
possível (`A-regua-v1.md`, fatia 05). Na rodada 194 (2026-12-17):
BTC a US$ 45.092,19 (fiat só termômetro), −6,54% desde a gênese
(US$ 48.248); **NIV em 0,9864 (−1,36% desde a gênese), 300 vivos, 0
falências, bad debt 0** (rodada 2026-12-17 05:52).

Critérios pré-registrados do forward: NIV dentro de ±5% em 30 dias
reais; zero bad debt; VOL absorvendo ≥ 3× a variação da NIV — medidos
só para a frente a partir do marco zero. Horizonte de 3 dias pontuado
(−1,60%); 10 dias vence em 2026-12-23; **30 dias vence em
2027-01-12** — portão de calendário rotulado, que não se antecipa nem
se finge (`SPEC-v1.md`, critérios pré-registrados).

**A ressalva honesta de circularidade parcial, que você deve ler
junto de qualquer número do forward:** os betas 0,10 (NIV) e 2,20
(VOL) são coeficientes assumidos do modelo, e o critério "VOL ≥ 3×
NIV" está embutido na fórmula (22×). O forward **executa o modelo, não
prova o cofre** (`SPEC-v1.md`, emenda v1.1 item 4; rodada 2026-12-17
05:52). O comportamento de dias é termômetro, não evidência de deriva
de década (`MANUAL.md`, seção 7).

## 6. Os gargalos

### 6.1 Deriva sem âncora — o gargalo nº 1 (fatia 08; fechada em 2026-12-17 como desenho com hipótese nomeada, texto histórico abaixo)

Em linguagem simples: se nada externo ancora a unidade (nem fiat, nem
cesta de bens), o ponto focal interno (preço de resgate que se move
devagar) segura a NIV como unidade de conta por anos? Com que deriva
por ano? Sem veredito congelado nesta v1 (`SPEC-v1.md`, buraco nº 3).

Três desenhos de solução foram testados e **reprovaram com número**:

- **C-DERIVA-1 — REPROVOU:** o custo de ambiguidade da deriva é
  **1,020%/ano** (9,4× o resíduo a Q = 100 × P); o μ (deriva) não é
  identificado pelo premium (o registro cronológico de rodadas (não publicado), burst hard
  2026-12-17; `SPEC-v1.md`, adendo do integrador).
- **C-DERIVA-2 — REPROVOU:** cláusula de deriva compartilhada 50/50
  corta a compensação de 1,020% para **0,631%/ano**, ainda 5,8× o
  resíduo a Q = 100 × P (o registro cronológico de rodadas (não publicado), rodada hard
  2026-12-17 04:52).
- **C-DERIVA-3 — REPROVOU:** índice interno de preços de uso mede o μ
  com erro central honesto de **1,050%/ano** (11,8× o resíduo, 3,0× o
  spread); a divergência D entre cestas defensáveis põe um piso D/2
  que nenhum n reduz, e wash sem stake cortável é grátis
  (`SPEC-v1.md`, emenda v1.1 item 3; rodada 2026-12-17 05:52).

O limite quantificado que fica: **quem denominar contrato longo em
NIV paga ~1%/ano de incerteza que o ledger não compensa**
(`SPEC-v1.md`, adendo do integrador). O próximo desenho, C-DERIVA-4,
tem uma **perna filosófica que é decisão sua, não técnica** —
unidade-cesta como definição declarada × gênese pagando o gap. O
material está preparado, nada foi decidido, e **não há urgência nem
trava no resto do projeto**: é para quando você quiser debater
(rodada 2026-12-17 05:52).

### 6.2 Adoção como unidade de conta — hipótese declarada, não provada

Ninguém usa, ninguém comprou, ninguém precificou. A fatia 09 fechou
como **condição quantificada + limite declarado** (share ≥ 27,11% de
Q e companhia, seção 3), nunca como "vai adotar" (`A-regua-v1.md`,
fatia 09; rodada 2026-12-17 05:52). Adoção real, liquidez real e
demanda medida em mercado são limites pós-v1.0: não se provam
localmente, e nenhuma fatia finge o contrário (`A-regua-v1.md`,
regras da régua). A sequência de adoção desenhada — primeiro o
detentor de BTC, depois o comerciante, por último o poupador — segue
sendo desenho, não fato.

## 7. Limites honestos (o que os números não provam)

- **Taxas herdadas de 2026-12-13, não remedidas:** tomador 4,47%/ano,
  sNIV 3,28%/ano no mercado-cheio (retido de 1,19 pp), régua estável
  3,8%/ano, régua de BTC emprestado 0,31%/ano. Elas precificam
  cenários declarados; remedí-las pode mover o ledger inteiro
  (`SPEC-v1.md`, "Quem paga"; `params_v1.py`, cabeçalho).
- **Reserva de 25% de Q é hipótese de cenário**, sem tamanho nem
  fonte congelados; sem ela, −50% rápido = 19,00% de Q de bad debt
  (seção 4) (`SPEC-v1.md`, adendo do integrador).
- **Parâmetros sem número adotado**, declarados em vez de inventados:
  ψ (teto de resgate do NIV-g) e o desconto de fila que dele decorre;
  fonte do premium
  fora do nanocosmo (no forward ele é estado interno, não preço de
  mercado observado); janela e ganho do ponto focal/EMA
  (`params_v1.py`, `PARAMETROS_AUSENTES_V1`). Os 40 coeficientes de
  controle do forward entraram em `params_v1.py` rotulados "assumido,
  não derivado nem medido" e passaram a ser lidos de lá, com teste
  anti-divergência e snapshot dourado (rodada 2026-12-17 06:02;
  corrigido nesta seção pela auditoria de fechamento 2026-12-17). A
  espessura-alvo da VOL foi promovida a parâmetro numerado (0,5 por
  1,0 de face sênior) na mesma rodada.
- **"Unidade" de Q/P é unidade de conta do modelo**, sem amarração
  econômica a sats além da gênese 1 NIV = 2.000 sats — a Q = 38 × P o
  sistema valeria 0,0428 BTC se unidade = NIV (`SPEC-v1.md`, emenda
  v1.1, item 4).
- **Claims rebaixadas pela auditoria** (12 ataques, 24 claims, 11
  rebaixadas): "desconto pequeno e honesto" do NIV-g é hipótese;
  "defender custa menos que atacar" (bNIV) é tese sem quantificação;
  o pacote é **parcialmente executável** — demo/testes/params/alarme
  sim; cofre/grade/custódia/NIV-g/Kc como sistema, não
  (`SPEC-v1.md`, adendo do integrador; rodada 2026-12-17 05:52).
- **Clientes ocultos: 6,3/10 no geral** (comum 7/10, técnico 6,5/10,
  apressado 5,5/10), 9 falhas reais, nenhuma de motor; as duas altas
  foram corrigidas e reverificadas. Médias/baixas registradas como
  limite: saída de `params_v1.py` crescida, lista manual de
  módulos no `run_tests.py`, sem troubleshooting/Windows para o
  usuário comum (rodada 2026-12-17 05:52).
- **Sem hardware, sem mundo:** não há celular de teste, testnet,
  mainnet, contrato no ar, piloto nem dinheiro real — por decisão do autor do projeto
  expressa. O que só o mundo provaria (adoção, liquidez, estabilidade
  de década, auditoria externa) é limite pós-v1.0 registrado, nunca
  bloqueio nem etapa pendente do autor (`SPEC-v1.md`, "O que ficou fora da
  v1"; `A-regua-v1.md`, regras da régua).
- **Mesmo completa, a v1 prova um desenho coerente, executável e
  atacado localmente — não prova adoção, liquidez nem estabilidade no
  mundo** (`SPEC-v1.md`, registro de congelamento).

## 8. Estado por fatia da régua v1.0 (20 fatias)

Critério de cada fatia em `A-regua-v1.md`; estado consolidado na
rodada 2026-12-17 05:52 e no o registro cronológico de rodadas (não publicado) (burst hard em
diante).

| Fatia | O que é | Estado |
|---|---|---|
| 01 | Especificação da família congelável (`SPEC-v1.md` + emenda v1.1) | **Fechada** |
| 02 | Tabela Bitiódica v1 congelada (buracos como limites) | **Fechada** |
| 03 | Motor executável do zero (stdlib, sem rede) | **Fechada** |
| 04 | Testes: um comando que funciona e falha de verdade (51/51) | **Fechada** |
| 05 | Nanocosmo forward íntegro (gênese 13/12, conservação, falência) | **Fechada** |
| 06 | Forward emulado pré-registrado aprovado (bootstrap 1.000, 100% na banda, zero bad debt; crash −75% após margin stop); forward real pós-v1.0 | **Fechada** |
| 07 | Alarme opção A executável (k = 7, painel M = 21, corte ponta a ponta) | **Fechada** |
| 08 | Deriva sem âncora (C-DERIVA-1/2/3 reprovaram; fechada 2026-12-17 por denominação rolante trimestral a par, comp 0,328%/ano, hipótese de aprendizado da taxa nomeada — ver deriva-fechamento.md) | **Fechada** (desenho com hipótese; juiz = observação real) |
| 09 | Adoção/unidade de conta como condição quantificada + limite | **Fechada** (condição, não prova) |
| 10 | Quem paga: ledger com pagador por linha, piso e escala mínima | **Fechada** (num ponto, taxas herdadas) |
| 11 | Crise VOL sem comprador na família inteira | **Fechada** (regra declarada) |
| 12 | Liquidação/bad debt: cascata e waterfall com número por cenário | **Fechada** (haircut é regra) |
| 13 | Manual em português para não-programador (`MANUAL.md`) | **Fechada** |
| 14 | Aceitação como usuário, só pelo manual (7,5/10, ressalvas corrigidas) | **Fechada** |
| 15 | Adversarial sobre a spec congelada (12 ataques A1–A12) | **Fechada** |
| 16 | Clientes ocultos (6,3/10; falhas reais corrigidas ou viraram limite) | **Fechada** |
| 17 | Demo de um comando (`hard_demo.py`, critérios C1–C6) | **Fechada** |
| 18 | Auditoria de claims (24 claims, 11 rebaixadas, correções aplicadas) | **Fechada** |
| 19 | Parâmetros versionados num lugar só (`params_v1.py`, origem por número) | **Fechada** |
| 20 | Relatório consolidado | **Fechada** (nota do integrador, 2026-12-17 06:16) |

Conta: **20/20 = 100%** na régua redefinida pelo autor do projeto em 2026-12-17
— calendário (06) fechado por forward emulado pré-registrado e deriva
(08) por desenho com hipótese nomeada; o forward real segue observação
pós-v1.0 (leituras 23/12/2026 e 12/01/2027), sem fingir calendário.
Rótulo inseparável e declarações obrigatórias:
`fechamento-v1-100.md`.

## 9. Como rodar (comandos reais do manual)

Você precisa de Python 3.10 ou mais novo e de nada mais: nenhuma
biblioteca externa, nenhum `pip install`, nenhuma rede. Os três
comandos abaixo não gravam estado do mundo simulado e não tocam em
dinheiro de verdade — porque não há dinheiro de verdade aqui
(`MANUAL.md`, seção 5):

```bash
cd simulator   # a partir da raiz do repositório
python3 --version
python3 hard_demo.py    # demo de um comando: emissão, choque -50%, resgate, limite -80%
python3 params_v1.py    # tabela de parâmetros congelados, com data e origem de cada número
python3 run_tests.py    # suíte completa (51/51 na conferência de 2026-12-17 06:16)
```

**Não rode** `run_continuous.py` só para olhar: ele grava e avança o
estado persistente do mundo simulado (`MANUAL.md`, seção 5). E leia a
saída sem se enganar: "cobertura de 400%" é da demo, "CR = 1,5" é do
desenho; índice 100 → 50 → 20 é termômetro do choque declarado, não
preço de moeda; PASSOU significa "a aritmética bateu com os critérios
fixados antes de rodar", não "funciona no mundo" (`MANUAL.md`,
seção 6).

Para continuar lendo, nesta ordem: `SPEC-v1.md` (especificação
congelada + emenda v1.1), `params_v1.py` (parâmetros executáveis),
`MANUAL.md` (manual para não-programador), `hard_demo.py` (demo com
critérios C1–C6 no topo) (`MANUAL.md`, seção 8).

## 10. Próximos passos

Em ordem de gargalo, não de facilidade (rodada 2026-12-17 05:52;
o registro cronológico de rodadas (não publicado), burst hard em diante):

1. **Deriva (fatia 08):** C-DERIVA-4 — protocolo forward
   pré-registrado de medição de D/ρ/s quando houver preço interno
   real, e a perna filosófica (unidade-cesta como definição declarada
   × gênese pagando o gap) para debate do autor do projeto, sem
   urgência e sem travar o resto.
2. **Calendário (fatia 06):** pontuar 10 dias em 2026-12-23 e 30 dias
   em 2027-01-12, nas datas, sem antecipar. (Os limiares numéricos de
   PASSOU/RESSALVA/REPROVOU foram pré-registrados na rodada hard de
   2026-12-17 04:32 — 10d: 2,9%/5,0% — segundo o registro cronológico de rodadas (não publicado); a
   `SPEC-v1.md` ainda registra essa lacuna como aberta, divergência
   a corrigir na spec, ver nota abaixo.)
3. **Migração técnica:** concluída em 2026-12-17 06:02 (forward lê
   os 40 coeficientes de `params_v1.py`, teste anti-divergência);
   auditoria de fechamento do mesmo dia migrou também S = 5,12 e
   N = 45 do alarme, que ainda viviam como literais.
4. **Remedir as taxas herdadas de 13/12** (tomador, sNIV, réguas) —
   pode mover o ledger e o share exigido; hoje elas são o elo mais
   velho da conta de quem paga (`SPEC-v1.md`, "Quem paga").
5. **Dar número ou manter ausente, declarando:** ψ do NIV-g,
   fonte do premium, ponto focal/EMA, tamanho
   e fonte da reserva (`params_v1.py`, `PARAMETROS_AUSENTES_V1`;
   `SPEC-v1.md`, adendo do integrador).
6. **Nada de testnet, mainnet ou dinheiro real** sem
   decisão expressa do autor do projeto. Adoção, liquidez e estabilidade no mundo
   seguem pós-v1.0 (`SPEC-v1.md`, "O que ficou fora da v1").

---

### Nota de consistência (divergências encontradas entre as fontes)

Registradas aqui em vez de escondidas, para o integrador corrigir nas
fontes — este relatório não edita nenhuma delas:

- A `SPEC-v1.md` (critérios pré-registrados) ainda diz que os
  limiares de PASSOU/RESSALVA/REPROVOU "ainda precisam ser
  pré-registrados antes de 2026-12-23", mas o registro cronológico de rodadas (não publicado) (rodada
  hard 2026-12-17 04:32) registra limiares pré-registrados (10d
  2,9%/5,0%). Um dos dois está atrasado.
- O adendo do integrador na `SPEC-v1.md` declara a espessura-alvo da
  VOL como o equity do cofre (0,5 por 1,0 de face sênior, 33% do
  pool), mas `params_v1.py` mantém `espessura_alvo_vol` em
  `PARAMETROS_AUSENTES_V1` como "SEM NUMERO adotado para a família".
- `params_v1.py` (`BURACOS_V1`) ainda lista "crise sem comprador de
  VOL integrada à família (fatia 11)" como buraco, embora a fatia 11
  tenha fechado em 2026-12-17 05:52 com regra declarada na emenda
  v1.1.
- O glossário do `MANUAL.md` define "horizonte" como "não é um dia
  nem um ano", mas a emenda v1.1 da `SPEC-v1.md` adotou horizonte =
  ano para o ledger fechar. O manual está atrasado nesse termo.
- A conta do Kc foi apontada pelos clientes ocultos como
  irreconciliável (rodada 2026-12-17 05:52) e RECONCILIADA na rodada
  06:12: a cobertura 2,91% vinha do orçamento antigo de 0,259% de
  Q/ano (`kc_rolagem_estresse.py`); sob o orçamento vigente de
  0,208% de Q/ano a cobertura é 2,34% (σ 49%) → 0,23% (σ 100%), e
  os números de crise foram recalculados (bad debt −50% rápido
  6,21% → 6,50% de Q). Direção registrada: o orçamento 0,208 manda,
  a cobertura corrige — subir o orçamento para 0,259 inverteria o
  ledger a Q=38×P (total 0,374 > spread 0,366).
- Share emprestado aparece como 30,8% (SPEC/manual), 30,76%
  (spread-alvo, emenda v1.1) e 27,11% (cobrir custo, emenda v1.1) —
  são três perguntas diferentes (spread-alvo arredondado, spread-alvo
  exato, custo), mas as fontes nem sempre dizem qual é qual na mesma
  frase. Este relatório separou as três na seção 3.

---

## Nota do integrador — fechamento da fatia 20 (2026-12-17 06:16 -03)

Conferido executando: este relatório fecha a fatia 20. **% v1.0:
85% → 90% (18/20).** Restam só a 06 (portão de calendário: 10 dias em
23/12, 30 dias em 2027-01-12) e a 08 (deriva sem âncora, gargalo;
C-DERIVA-4 tem perna filosófica que é decisão do autor do projeto, sem urgência
e sem travar o resto). Das inconsistências listadas acima, o
integrador corrigiu nesta rodada: limiares forward (adendo na
`SPEC-v1.md`: já pré-registrados em `criterios_forward_v1.md`),
espessura-alvo promovida a parâmetro numerado em `params_v1.py`
(0,5 por 1,0 de face sênior), crise integrada fora de `BURACOS_V1`, e
horizonte = ano no glossário do `MANUAL.md`. Seguem abertas, como
limite declarado: a distinção entre os três shares (separados na
seção 3). [Adendo 2026-12-17 06:12 -03: a conta do Kc, limite
declarado acima, foi reconciliada — cobertura 2,91%→2,34% sob o
orçamento de 0,208% de Q/ano, crise recalculada; ver seção de
inconsistências. Nenhuma fatia muda de veredito.] Na mesma
rodada, os 40 coeficientes de controle do forward passaram a ser
lidos de `params_v1.py` (teste anti-divergência + snapshot dourado,
sem mudar comportamento) e a suíte foi a **51/51**. Forward rodada
195: BTC US$ 44.952,93 (exchange de referência BTC/USDT via feed de mercado, 09:06 UTC;
fiat só termômetro), NIV 0,9861 (−1,39% desde a gênese), 300 vivos,
0 falências, bad debt 0. Dinheiro real: nenhum.
