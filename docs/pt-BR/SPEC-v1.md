# BitChem / NIV — Especificação da família v1

> **Nota de publicação (2026-12-17):** documento histórico em português,
> publicado com caminhos ajustados ao repositório e nomes de plataformas
> comerciais genericizados. Status vigente: **100% do desenho, do motor e
> das simulações/adversarial da v1.0 — não é um produto**: adoção = 0, não
> há como guardar dinheiro, e estabilidade/deriva/adoção na vida real não
> foram provadas; leituras de observação pós-v1.0 em 2026-12-23 e
> 2027-01-12. Contagens de testes, arquivos e rodadas no texto são as do
> momento de escrita. Referências a notas de rodada não publicadas estão
> marcadas como tal; o índice do que é público está em `../RESEARCH-LOG.md`.


**Versão:** v1, congelada em **2026-12-17**. Projeto de pesquisa:
não há testnet, mainnet nem dinheiro real.
Mudança neste desenho vira v1.1/v1.2 com changelog — nunca reescrita
silenciosa. Os números vigentes vivem em `../../simulator/params_v1.py`;
esta especificação e aquele arquivo têm os mesmos números, conferidos
por script no ato do congelamento.

## O que você está lendo, em linguagem simples

O pedido original foi uma moeda que não derive de fiat: reserva de valor e
unidade de conta com estabilidade comparável à de moedas fortes, sem
peg cambial e sem cesta como alvo. O BitChem é o laboratório; a NIV
(o Nivônio, Nv, elemento nº 1 da Tabela Bitiódica) é a moeda sênior.
O lastro é o próprio BTC, sobrecolateralizado: emite-se contra BTC
travado e resgata-se em BTC. Lastro em BTC não é peg em BTC: R
(BTC por moeda no resgate) flutua.

Três regras não negociáveis, do autor do projeto desde 2026-12-13:

1. **Fiat é só termômetro.** Dólar/euro/franco aparecem apenas como
   índice de comparação. Nunca alvo, lastro ou resgate.
2. **Nenhum preço é inventado.** Inventam-se parâmetros e teses; o
   preço emerge do BTC real e de comportamento modelado declarado.
   Gênese: **1 NIV = 2.000 sats**; preço primário em BTC/satoshis.
3. **Marco zero forward.** O projeto começou em 2026-12-13; o passado
   do BTC não é evidência. Cenários de estresse são hipótese
   declarada, ancorada no preço real atual, nunca prova histórica.

## Elementos da família v1

Eixos da Tabela Bitiódica (do autor do projeto, 2026-12-13): massa = razão de
colateral (CR), carga = senioridade, spin = velocidade de
circulação/resgate, meia-vida = vencimento, estabilidade =
volatilidade medida; beta = coeficiente do retorno do BTC na fórmula
do nanocosmo (derivado, não inventado).

| Elemento | Função | Massa (CR) | Carga | Spin | Meia-vida | Beta ao BTC | Quem paga |
|---|---|---|---|---|---|---|---|
| **BTC** (vácuo/substância) | Lastro e vácuo quântico do sistema | — | 0 | imediato | — | 1,00 | Ninguém (exógeno) |
| **NIV (Nv)** | Unidade de conta e reserva sênior | 1,5 | +1 (sênior) | resgate ~1 dia | perpétua | 0,10 | Cunhador (equity) + spread/demurrage |
| **VOL** | Absorver choque morrendo primeiro (tranche júnior) | 0,25 | −1 (júnior) | ~30 dias | perpétua, decai | 2,20 | Detentor da VOL (perde primeiro) |
| **sNIV** | Poupança travada com rendimento | 1,5 | +1 | ~30 dias | 30 dias | 0,10 | Taxa do tomador (spread) |
| **bNIV** | Título de contração: compra desconto na crise | 1,5 | 0 | ~90 dias | 90 dias | 0,05 | Detentor (trava capital; ganha se o premium cair) |
| **NIV-g** | Pagamento: isótopo do NIV com spin de transferência alto | 1,5 | +1 | transferência instantânea por canal/netting; resgate capado (ψ) | perpétua | 0,10 | LSP com capital próprio cunhando contra BTC; hub não-custodial |
| **Kc** | Compromisso pré-crash negociável; termômetro público do custo da proteção | colateral BTC travado que não sai na transferência | 0 | 30 dias (quantidade flutuante) | 30 dias | — | Orçamento fixo de 0,208% de Q/ano; cobertura encolhe no estresse |

Notas honestas sobre a tabela:

- **Todos os betas são ≥ 0.** Não há antipartícula interna: a
  absorção de choque é por morte ordenada (VOL primeiro), não por
  hedge. Isso é limite declarado da v1, não detalhe esquecido.
- **Kc não é fonte de capital.** A preço justo ele nasce negativo
  como investimento; o que ele faz é revelar o subsídio que o escrow
  escondia e publicar o custo da proteção. Orçamento fixo,
  quantidade flutuante: cobertura de 2,34% de Q em calma (σ 49%)
  cai para 0,23% de Q a σ 100% — proteção pró-cíclica declarada,
  nunca pilar de solvência.
  [Adendo 2026-12-17: o tampão do Kc é 0,378% de Q
  (`params_v1.py`, `kc_tampao_90d_sigma100`; reconciliado em
  2026-12-17 06:12 sob o orçamento vigente de 0,208% de Q/ano,
  substituindo 0,3654% de Q do orçamento antigo). Em linguagem
  simples: é uma reserva guardada aos poucos para aguentar 90 dias
  de pânico (σ 100%) — estoque-alvo de reserva, não cobertura
  instantânea nem custo anual. Encher esse tampão com o resíduo
  inteiro leva ~8,8 anos calmos na rota barata a Q=38×P (8,71 anos
  com o resíduo preciso de 0,0434% de Q/ano; `alocacao_residuo.py`).
  Nenhuma fatia muda de veredito.]
- **NIV-g separa spin de transferência de spin de resgate.**
  Transferir é instantâneo e ilimitado por canal/netting; resgatar
  é capado. Fila de resgate gera desconto pequeno e honesto, não
  corrida. O canal é financiado por LSP com capital próprio
  cunhando contra BTC (0,0093% de Q/ano na régua protocolo de lending de referência BTC;
  0,114% de Q/ano na régua estável), com hub não-custodial de
  janela de 1h — hub custodial único reprovou.

## Regras de cunhagem, resgate, contração e liquidação

- **Cunhagem.** NIV nasce contra BTC travado em cofre com
  **CR = 1,5** (massa 1,5: para cada unidade emitida, 1,5 de valor
  em BTC travado à cotação do momento). Quem cunha é o tomador/
  cunhador, que posta o equity que absorve a primeira perda do
  cofre. sNIV é NIV travado por 30 dias; bNIV é compromisso de
  contração por 90 dias; NIV-g é isótopo de pagamento do mesmo NIV.
- **Resgate.** Resgata-se em BTC ao R vigente (BTC/moeda, flutuante).
  Resgate da VOL só do excedente acima da espessura-alvo: resgate
  instantâneo do pool da VOL reprovou em teste (a fuga da VOL
  contamina a NIV). NIV-g resgata sob teto ψ, com fila e desconto
  declarado quando a fila alonga.
- **Contração.** Quando o premium cai (moeda abaixo do ponto focal),
  o bNIV financia a contração: quem detém bNIV travou capital antes
  e é pago pelo desconto na crise. A defesa é assimétrica por
  desenho: defender custa menos que atacar.
- **Liquidação.** Abaixo de **CR = 1,5**, liquidação gradual por
  grade pré-assinada a frio: espaçamento de 2% em R, 16 transações
  por cofre, bônus de liquidação de 10%. Custódia limiar das
  transações pré-assinadas (2 conjuntos 3-de-5 diversos, heartbeat
  anual, recuperação 2-de-3 separada); chave nunca online.
  Waterfall do resto, nesta ordem: equity do cunhador → reserva →
  VOL (morte ordenada) → haircut do sênior. Zero bad debt é critério
  pré-registrado do forward, não fato provado para crash severo —
  a cascata integrada em crash declarado é trabalho aberto
  (fatia 12 da régua), e esta spec não finge o contrário.
  [Superado pela emenda v1.1 abaixo: cascata executada, regra de
  haircut declarada — auditoria de fechamento 2026-12-17.]
- **Operadores (opção A, decisão do autor do projeto de 2026-12-15).** Identidade
  persistente + stake travado cortável por prova externa de controle
  comum + teto de grupo **k = 7**. Stake **S′ = 5,59** unidades,
  franquia **X = S**, caução do acusador **C ~ S**, recompensa ao
  delator **b = 0,25** do corte, apelação por 2/3 (N = 45).
  M = 21 operadores; pool cortável **P = 56,32** unidades.
  Detecção estatística de controle comum foi medida ineficaz — por
  isso a prova é externa, não estatística.

## Quem paga a estabilidade (ledger congelado)

Escala mínima: **Q = 38 × P** para o demurrage ficar ≤ 0,1% por
horizonte (Q de referência herdado: 2.142 unidades, ≈38,03 × P —
arredondamento herdado, registrado como tal em `params_v1.py`).
Abaixo disso, o custo fixo dos operadores não dilui e o bootstrap
não fecha sem subsídio declarado.

A Q = 38 × P, em % de Q/ano:

| Linha | Rota barata (LSP régua protocolo de lending de referência BTC) | Régua estável |
|---|---|---|
| Spread retido (cenário sNIV) | **0,366** | **0,366** |
| Custo total (operadores + hub + Kc 0,208 + canal) | **0,323** | **0,427** |
| Resíduo | **+0,043** | negativo (spread só cobre de Q ≈ 91 × P) |
| Piso permanente (Q → ∞) | **0,217** | **0,322** |

Quem financia, dito sem rodeio: **a demanda pela própria
estabilidade** — tomador pagando spread e detentor aceitando
rendimento baixo. Não é a VOL, não é rendimento de colateral.
O spread de 0,366% de Q/ano exige share emprestado de 30,8% de Q no
cenário mercado-cheio; se o sNIV precisar pagar a régua estável de
3,8%/ano, o share exigido (54,6%) é impossível a 50% de utilização.
Demanda real não foi medida: isto é condição quantificada + limite
declarado, nunca "vai adotar".

**Taxas herdadas, não remedidas.** Tomador 4,47%/ano, sNIV
3,28%/ano no mercado-cheio (retido 1,19 pp), régua estável
3,8%/ano, régua protocolo de lending de referência BTC 0,31%/ano — todas herdadas de 2026-12-13 e
rotuladas assim em `params_v1.py`. Elas precificam cenários
declarados; remedí-las é trabalho aberto e pode mover o ledger.

## Tabela Bitiódica v1 congelada — e os buracos como limites

Núcleo v1 congelado: **BTC / NIV / VOL / sNIV / bNIV / NIV-g / Kc**.
Termômetros, não capital: preço público do Kc, premium da NIV,
cobertura vigente do Kc. Custo que não é elemento: operadores opção
A (M = 21, k = 7), hub t = 2 stakes (fixo, dilui com Q), âncora
on-chain rara com orçamento próprio (a Q = 38 × P, orçamento de
0,01% de Q/ano compra menos de 1 transação/ano a 5 sat/vB; âncora
mensal nesse orçamento pede Q ≈ 799 × P — liquidação off-chain com
âncora rara é regra nesta escala, não otimização).

Buracos de função restantes, declarados como **limites da v1**
(não bloqueios, não promessas):

1. **Beta negativo** (ganhar quando o BTC cai): sem pagador interno
   por conservação; a rota barata é perpétuo inverso em venue
   externa. Ver INV abaixo.
2. **Pagador do bootstrap** abaixo de Q = 38 × P: a Q = P o
   demurrage necessário seria 3,80%/horizonte contra teto de 0,10%.
   A v1 declara a escala mínima em vez de fingir bootstrap grátis.
3. **Deriva sem âncora no longo prazo:** [fechada em 2026-12-17 como
   desenho com hipótese nomeada — adendo da fatia 08 abaixo; texto
   histórico:] o ponto focal interno (EMA/preço de resgate lento) segura
   a unidade em que condições, e com que deriva por ano, era o gargalo
   aberto nº 1. O forward curto (dias) é termômetro, não evidência de
   deriva de década.
4. **Adoção como unidade de conta:** condição quantificada acima;
   adoção real não se prova localmente. Limite pós-v1.0.
5. **Crise sem comprador de VOL** atravessando a família inteira:
   a tranche está testada (fuga piora o haircut do sênior), o
   cenário integrado NIV/sNIV/bNIV/Kc ainda não. Aberto (fatia 11).
   [Superado pela emenda v1.1 abaixo: cenário executado em
   `crise_integrada.py`, VOL sem comprador não drena nem
   recapitaliza — auditoria de fechamento 2026-12-17.]

## O que ficou fora da v1, e por quê

- **INV (beta negativo): fora.** Antipartícula interna é escassa por
  conservação (a VOL pagadora emergente capa o INV em fração
  pequena); a rota viável é perpétuo inverso com margem em BTC numa
  venue externa — preço = venue + funding virando no crash.
  Dependência de venue externa é pós-v1.0 por desenho ("só nós e
  código"). INV 1x nunca liquida, mas morre devagar na alta, espelho
  da VOL. Registrado em `inv_beta_negativo.py` (2026-12-16 23:13).
- **Isótopos NIV-c / NIV-p:** catalogados na Tabela v0, fora do
  núcleo v1 — a função (proteção contra contração) ficou com
  bNIV/Kc nesta versão; reentram se a distinção criar função nova
  medida, via v1.1+.
- **Escrow sem saque:** não existe sem covenant no BTC (script
  restringe quem assina/quando, não destino). Semeadura, se existir,
  é empréstimo precificado — nunca escrow fingido.
- **Hub custodial único e semeadura custodial:** reprovados
  (stake fixo não escala; roubável = inventário inteiro). Rota v1:
  LSP capital próprio + hub não-custodial.
- **Testnet, mainnet, dinheiro real, piloto com
  pessoas:** fora por decisão expressa do autor do projeto. Tudo em simulação. Adoção real, liquidez real, auditoria externa e contrato
  on-chain são limites pós-v1.0, nunca bloqueios da v1.0.

## Critérios pré-registrados (forward, marco zero 2026-12-13)

NIV dentro de ±5% em 30 dias reais; zero bad debt; VOL absorvendo
≥ 3× a variação da NIV — medidos só no forward a partir do marco
zero. Horizonte de 3 dias pontuado (−1,60%); 10 dias em 2026-12-23;
30 dias vence em **2027-01-12**. [Adendo 2026-12-17 07:18 -03, ordem
do autor do projeto: esse horizonte deixou de ser portão da v1.0 e virou leitura
de observação pós-v1.0 com dados reais de mercado; não se antecipa nem
se finge — a v1.0 fechou sem ele, e se a leitura reprovar, reabre o
desenho como achado pós-v1.0.] Limiares numéricos de PASSOU/RESSALVA/REPROVOU por horizonte estão
pré-registrados em `criterios_forward_v1.md` (adendo de
2026-12-17); texto anterior dizia que faltavam — superado.

## Registro de congelamento

- **Data:** 2026-12-17. **Artefatos:** esta `SPEC-v1.md` +
  `params_v1.py` (executável, stdlib, imprime a tabela de
  parâmetros com data/origem de cada número).
- **Fontes consolidadas:** núcleo v1 de `tabela_v1_sem_pagador.py`
  (2026-12-17 00:43), ledger de `tabela_v1_1.py` (2026-12-17 03:13),
  síntese do alarme `alarm_synthesis.py` (2026-12-16 22:13), eixos e
  betas de `bitiodic_table.py` (2026-12-16 22:43), condição de share
  de `share_sniv_minimo.py` (2026-12-17 04:13), régua em
  `A-regua-v1.md` (fatias 01, 02, 19).
- **Limite final, declarado:** mesmo completa, a v1 prova um desenho
  coerente, executável e atacado localmente — não prova adoção,
  liquidez nem estabilidade no mundo. Isso é pós-v1.0, e nenhuma
  linha acima finge o contrário.

## Emenda v1.1 — 2026-12-17 05:02 -03 (changelog, sem reescrita silenciosa)

Origem: crise integrada (`crise_integrada.py`), consolidação
adoção/pagador (`adocao_pagador_v1.py`), C-DERIVA-3 (`c_deriva3.py`) e
conselho adversarial + auditoria de claims sobre esta spec
(auditoria adversarial da spec (nota de rodada não publicada),
12 ataques A1–A12, 24 claims, 11 rebaixadas). O que muda é declaração
de regra/limite com número; nenhum parâmetro de `params_v1.py` mudou.

1. **Crise e liquidação (fatias 11/12, regra declarada).** Cenário
   hipotético declarado, família inteira, VOL sem comprador, waterfall
   reserva → VOL → Kc/bNIV auxiliares → haircut sênior, conservação por
   assert: −50% rápido = bad debt 6,50% de Q **com a reserva de 25% de Q assumida no cenário e nunca acumulada; sem ela, 19,00% de Q** (haircut 7,6% da face
   restante); −75% rápido = 49,60% de Q (haircut 57,7%); lento zera bad
   debt só desalavancando (liquida 93–94% da face — encolher não é
   estabilidade). **Regra v1.1: haircut sênior em crash severo rápido é
   regra declarada, não acidente**; zero bad debt a −50%/−75% rápido
   exigiria CR inicial ≈1,63/≈3,66, o que cobraria capital da adoção.
   Cunhagem a CR 1,5 = limiar de liquidação 1,5 é buffer zero (A1):
   queda de 10% liquida 37,5% da dívida e paga bônus de 3,75% de Q
   (87× o resíduo anual) — custo de liquidação fora do ledger anual,
   pago pelo equity/VOL, agora declarado. A demo a cobertura 400%
   (haircut 0 a −50%) **não** é o desenho desta spec (A2: a CR 1,5,
   −50% sem liquidação a tempo = haircut de 25%).
2. **Adoção e quem paga (fatias 09/10, condição + limite).** Condição
   simultânea a Q = 38×P, mercado-cheio: share emprestado ≥27,11% de Q
   (30,76% p/ o spread-alvo), depósito sNIV ≥54,22% de Q, float NIV-g
   3% de Q do LSP; sNIV exigindo régua estável com canal na régua
   estável estoura a partição (130,6% de Q) — impossível a 50% de
   utilização. Ledger completo com pagador por linha e conservação por
   assert em `adocao_pagador_v1.py`. **Âncora mensal a 38×P custa
   0,210% de Q/ano e não cabe no resíduo** (cabem 2,47 tx/ano; mensal
   pede Q ≥80,6×P na rota barata) — âncora rara é a regra nesta escala.
   Spread é pró-cíclico (A9) e taxas seguem herdadas/não remedidas.
3. **Deriva (fatia 08, segue aberta).** C-DERIVA-3 REPROVOU: índice
   interno de preços de uso mede μ com erro central honesto de
   1,050%/ano (11,8× o resíduo, 3,0× o spread); divergência D entre
   cestas defensáveis põe piso D/2 que n nenhum reduz. Próximo desenho
   C-DERIVA-4 tem perna filosófica (unidade-cesta como definição
   declarada × gênese pagando o gap) que é decisão do autor do projeto, não
   técnica — material preparado, nada decidido aqui.
4. **Correções de claim (fatias 15/18).** Betas são coeficientes
   assumidos do modelo do nanocosmo, não derivados nem conservantes
   (pool CR 1,5 implica β 0,80 ≠ 1,00; A5) — e o critério "VOL ≥3×
   NIV" está embutido na fórmula (22×): o forward não o prova, só o
   executa. Parâmetros de controle do forward (ψ, espessura-alvo da
   VOL, fonte do premium, coeficientes −0,03·ln/−0,10·premium,
   expectativas `exp_ret`) não estão congelados nesta spec (A4) —
   limite declarado até entrarem em `params_v1.py`. "Unidade" de Q/P é
   unidade de conta do modelo, sem amarração econômica a sats além da
   gênese 1 NIV = 2.000 sats (A6: a 38×P o sistema valeria 0,0428 BTC
   se unidade = NIV); horizonte do demurrage só fecha o ledger se
   horizonte = ano (A7, definição adotada nesta emenda); apelação
   N = 45 exige jurado externo financiado, sem pagador no ledger —
   sem júri financiado, vale a prova autoautenticável (A8). Fiat segue
   só termômetro (auditoria: OK, sem peg escondido).

### Adendo do integrador — 2026-12-17 05:52 -03 (fechamento 09/10/11/12/15/18)

Correções restantes do conselho adversarial (A1–A12) e da auditoria de
claims, declaradas sem mudar parâmetro numérico:

- **Espessura e reserva (A2/A3):** a espessura-alvo da VOL no desenho
  CR = 1,5 é o equity do cofre: 0,5 por 1,0 de face sênior (33% do
  pool); resgate da VOL só do excedente acima disso. A crise integrada
  (`crise_integrada.py`) assumiu reserva de 25% de Q em BTC como
  hipótese declarada de cenário — **não** é tamanho congelado da
  reserva nem tem fonte de financiamento no ledger; sem essa reserva,
  o bad debt a −50% rápido sobe de 6,50% para 19,00% de Q. Tamanho e
  fonte da reserva seguem limite aberto declarado.
- **Claims rebaixadas (auditoria nº 7, 8, 19, 22, 24):** "desconto
  pequeno e honesto" do NIV-g é hipótese até ψ ter número e simulação;
  "defender custa menos que atacar" (bNIV) é tese sem quantificação;
  "quem financia é a demanda pela estabilidade" vale como condição
  quantificada para tomador/sNIV (1 de 4 papéis; VOL, equity do
  cunhador e LSP sem condição de demanda medida); o ledger "fecha num
  ponto, com taxas herdadas de 13/12 não remedidas, sem custo de
  crise" — sensibilidade: retido de 1,19 pp para 0,60 pp eleva o share
  exigido de 30,8% para 61% de Q; o pacote é **parcialmente
  executável** (demo/testes/params/alarme sim; cofre/grade/custódia/
  NIV-g/Kc como sistema, não).
- **Deriva com preço (A12):** o custo de ambiguidade medido
  (C-DERIVA-1: 1,020%/ano; C-DERIVA-3: índice interno erra
  1,050%/ano no central) é limite quantificado da unidade de conta:
  quem denominar contrato longo em NIV paga ~1%/ano de incerteza que
  o ledger não compensa. Fatia 08 segue aberta; C-DERIVA-4 tem perna
  filosófica que é decisão do autor do projeto (unidade-cesta como definição
  declarada × gênese pagando o gap) — nada decidido aqui.

### Adendo do integrador — 2026-12-17 06:13 -03 (consistência, fatia 20)

Correções de consistência encontradas ao escrever o relatório
consolidado (`RELATORIO-CONSOLIDADO-v1.md`), sem mudar parâmetro:

- **Limiares forward já pré-registrados:** a seção "Critérios
  pré-registrados" acima diz que os limiares de
  PASSOU/RESSALVA/REPROVOU "ainda precisam ser pré-registrados antes
  de 2026-12-23" — frase vencida. Eles foram pré-registrados em
  2026-12-17 em `criterios_forward_v1.md` (10 dias:
  PASSOU |Δ|≤2,9%, ressalva até 5,0%, REPROVOU >5,0%; 30 dias:
  PASSOU ≤5,0%, ressalva até 10,0%, REPROVOU >10,0%, com cláusula de
  pior caso BTC<−30%; bad debt zero sem ressalva; absorção VOL não
  mensurável sem série, teto PASSOU COM RESSALVA). Vale esse arquivo;
  a frase antiga fica como registro do congelamento inicial.
- **Espessura-alvo:** o adendo de 05:52 definiu a espessura-alvo da
  VOL como o equity do cofre a CR=1,5 (0,5 por 1,0 de face sênior,
  33% do pool). `params_v1.py` ainda a lista em
  `PARAMETROS_AUSENTES_V1`; a promoção a parâmetro numerado, com
  changelog, é passo do integrador registrado na rodada — até lá,
  vale a definição desta spec, não o "sem número" do arquivo.
- **Horizonte = ano** (emenda v1.1, item 4) também corrige o
  glossário do `MANUAL.md`, que dizia o contrário; corrigido no
  manual nesta data.

### Adendo — 2026-12-17 (fechamento da fatia 08, deriva)

Origem: ordem do autor do projeto de 2026-12-17 06:40 -03 (terminar sem esperar
o mundo; "só pesquisa e código" — o que só tempo real provaria vira limite
pós-v1.0, nunca trava). Este adendo **supera** o buraco nº 3, o item 3
da emenda v1.1 e o limite A12 acima, que ficam como registro histórico.
Evidência executável: `c_deriva_fechamento.py` (critério pré-registrado
no docstring, PASSOU nos 5 itens; Monte Carlo 0,329%/ano vs analítico
0,328%/ano; conservação por assert no ledger do fundo).

**Regra adotada — denominação rolante com reajuste trimestral a par
(CRTP).** Contrato longo denominado em NIV só existe registrado com
reajuste a cada 90 dias à taxa de mercado liquidada do sistema
(tomador/sNIV; não é índice de bens, não é cesta-alvo, não é fiat) e
saída mútua a par em cada reajuste, em coortes mensais escalonadas
(máximo de 1/3 do estoque registrado por mês; no estoque de referência
de 30,8% de Q, 10,3% de Q/mês, abaixo do share emprestado mínimo de
27,11% de Q da condição de adoção). Saída é contra a contraparte, sem
garantia do sistema; não refinanciar cai na waterfall existente. Taxa
administrada/parada voida o registro e vale a saída a par — sem
aprendizado da taxa, a compensação volta a ~1,040%/ano (condição
declarada, não escondida).

**Números (cenário central herdado C-DERIVA-1/3, declarado, não
medição):** compensação média de ambiguidade em T=5 anos de
**0,328%/ano** sobre o principal denominado (era 1,020%/ano sem
desenho, −67,9%; cláusula 50/50 com índice era 0,631%/ano dependendo
de medição não sustentada; erro central do índice interno, 1,050%/ano);
gap credor/devedor de **0,635%/ano** (era 2,040%/ano). A ambiguidade de
nível de μ só fica travada no primeiro trimestre; depois resta a
divergência D/2 entre a cesta da parte e a média do mercado, mais
prêmio de variância e custo de reajuste declarado.

**Quem paga:** o sistema subsidia só até o resíduo livre — teto de
estoque denominado subsidiado de **13,1% de Q a 38×P** e **33,3% de Q a
100×P** (estoque de referência de 30,8% de Q custa 0,101% de Q/ano,
dentro do resíduo de 0,109% a 100×P). Acima do teto, quem denomina
longo paga prêmio explícito de 0,328%/ano sobre o excedente ao fundo
de deriva, que paga a compensação até o saldo e nunca fica negativo.
VOL/sNIV/tomador não pagam deriva neste desenho. Parâmetros em
`params_v1.py` (`deriva_*`, mesma data).

**Limite pós-v1.0 declarado (não trava):** isto não prova estabilidade
de poder de compra por década, nem D real, aprendizado real da taxa,
custo real de reajuste, saltos de regime de μ ou demanda por
denominação longa — só uso real mede. Limiares quantificados para a
compensação ficar dentro do spread no central: D ≤ 0,583%/ano, custo
de reajuste ≤ 0,015%/reajuste, ≤ ~1 salto de regime de μ em 5 anos.
Acima dos limiares, teto/prêmio se ajusta e o sistema segue sem pagar
além do resíduo: o custo vira preço explícito de quem denomina, nunca
ameaça ao ledger nem espera de 60 meses de medição.

### Adendo — 2026-12-17 07:05 -03 (margin stop do nanocosmo; changelog)

Origem: forward emulado da fatia 06 REPROVOU em A1/A4 na primeira
execução (bad debt 2,46 e 37 falências no crash −75%; detalhe e
antes/depois em
`forward-emulado-fechamento.md`).
Causa: no nanocosmo a alavancagem era multiplicador sobre o wealth
corrente, sem dívida nem liquidação — incoerente com a regra de
liquidação da fatia 12 declarada acima. Correção de desenho, sem
reescrever o veredito anterior nem mover limiar:

- **Regra nova (motor `nanocosm_forward.py`, réplica
  `forward_emulado.py` equivalente provada):** dívida de margem
  nominal fixa por cliente alavancado (exposição = wealth +
  dívida; dívida só sobe realavancando lucros até o múltiplo da
  personalidade, nunca desce sozinha). Abaixo de CR = 1,5
  (`cr_liquidacao`, fatia 12) a posição fecha inteira ao longo do
  caminho da rodada: equity pré-bônus = 0,5×dívida, bônus de 10%
  da dívida (`bonus_liquidacao`) para a reserva, cliente
  desalavancado em NIV até wealth ≥ initial
  (`margin_stop_reentrada_fracao_inicial` = 1,0, parâmetro novo em
  `params_v1.py` nesta data), quando pode realavancar.
- **Diferença declarada para o cofre da fatia 12:** lá a liquidação
  é gradual por grade (protege o sênior); na conta de margem o
  fechamento é total no gatilho, porque liquidar gradual mantendo
  CR = 1,5 deixa alavancagem efetiva de 3× e o equity morre como
  f³ na rampa de −75% (falência em massa de novo). Mesmo CR, mesmo
  bônus, geometria diferente porque o protegido é outro.
- **Limite que continua:** execução supõe caminho contínuo dentro
  da rodada (grade pré-assinada); gap sem liquidez através do
  gatilho ainda gera bad debt — registrado explicitamente, nunca
  apagado — e a cláusula de haircut da emenda v1.1 para crash
  severo rápido do cofre não muda. O margin stop fecha o buraco
  "alavancagem sem liquidação antes do zero" do nanocosmo; não
  prova comprador de VOL, adoção nem liquidez real.
- **Forward real:** desenho antigo pontuado até a rodada 198
  (índice 0,9862); adoção marcada no estado
  (`margin_stop.adopted_at_round = 198`) na rodada seguinte, com
  dívida inicial (alavancagem−1)×wealth corrente. Contagem do
  desenho novo declarada daí em diante, sem reconstruir o passado.
