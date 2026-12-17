# Manual da família BitChem/NIV — para você ler sem programar

> **Nota de publicação (2026-12-17):** documento histórico em português,
> publicado com caminhos ajustados ao repositório e nomes de plataformas
> comerciais genericizados. Status vigente: **100% do desenho, do motor e
> das simulações/adversarial da v1.0 — não é um produto**: adoção = 0, não
> há como guardar dinheiro, e estabilidade/deriva/adoção na vida real não
> foram provadas; leituras de observação pós-v1.0 em 2026-12-23 e
> 2027-01-12. Contagens de testes, arquivos e rodadas no texto são as do
> momento de escrita. Referências a notas de rodada não publicadas estão
> marcadas como tal; o índice do que é público está em `../RESEARCH-LOG.md`.


> **Em uma frase:** você está olhando um laboratório de pesquisa que tenta
> construir uma unidade de conta estável a partir do bitcoin, sem copiar
> o dólar, o euro ou qualquer moeda de governo — e este manual explica
> o que cada peça faz, quem pagaria a conta, como você roda a demonstração
> e, com a mesma importância, o que os números **não** provam.

**Estado do projeto:** pesquisa. Não há
testnet, mainnet, contrato no ar, piloto com pessoas nem dinheiro real.
Nenhuma moeda desta família tem comprador hoje: demanda é hipótese
declarada, nunca fato. Este manual não é recomendação de investimento —
não há o que comprar aqui.

Os números citados vêm da especificação congelada `SPEC-v1.md` e do
arquivo executável `../../simulator/params_v1.py`, ambos de 2026-12-17. Se um dia eles divergirem deste manual, valem aqueles dois
arquivos — e a divergência deve ser corrigida, não escondida.

---

## 1. A ideia, em linguagem simples

Imagine que você quer guardar valor e fazer contas numa unidade que não
sacode como o bitcoin, mas também não é um dólar disfarçado. A aposta
do BitChem é: trave bitcoin de sobra num cofre, emita contra ele uma
unidade mais calma (a **NIV**), e faça outra peça (a **VOL**) apanhar
primeiro quando o bitcoin cair. A calma da NIV não vem de graça nem de
mágica: vem de colateral excedente, de quem aceita perder primeiro e de
taxas pagas por quem usa o sistema. A pergunta central do projeto é
sempre a mesma: **quem compraria, por quê e a que preço — e quem paga a
estabilidade?**

Três regras não negociáveis, desde 2026-12-13:

1. **Fiat é só termômetro.** Dólar, euro e franco suíço aparecem apenas
   como régua de comparação ("a NIV variou tanto medida em dólar").
   Nunca são alvo, lastro ou moeda de resgate. Não há peg cambial nem
   cesta de moedas como meta.
2. **Nenhum preço de moeda é inventado.** Inventam-se os parâmetros e as
   teses; o preço teria de emergir do BTC real e do comportamento de
   pessoas reais — que ainda não existem neste sistema. A gênese
   declarada é **1 NIV = 2.000 sats** (satoshi é a menor fração do
   bitcoin), e o preço primário é medido em BTC/satoshis, não em fiat.
3. **Marco zero para a frente.** O projeto começou em 2026-12-13 e o
   passado do bitcoin não conta como evidência. Os testes que valem são
   os que o tempo real ainda vai produzir (veja a seção 7). Cenários de
   estresse ("e se cair 50%?") são hipótese declarada, nunca prova
   histórica.

Um cuidado de leitura: **lastro em BTC não é peg em BTC.** O resgate é
pago em bitcoin, mas a quantidade de BTC por NIV (chamada de **R**)
flutua devagar. Se R fosse fixo, a NIV seria só um recibo de bitcoin e
sacudiria junto com ele.

---

## 2. A família, peça por peça

O BitChem brinca de tabela periódica: a **Tabela Bitiódica**. Cada
"elemento" tem massa (quanto colateral carrega), carga (quem é sênior,
quem apanha primeiro), spin (velocidade de circulação/resgate) e
meia-vida (vencimento). Você não precisa decorar os eixos; precisa
entender a função de cada peça.

| Peça | Para que serve, em palavras simples | Quem paga / quem perde primeiro |
|---|---|---|
| **BTC** | O lastro e o "vácuo" do sistema: tudo nasce travando bitcoin e tudo resgata em bitcoin. É a substância da qual a família deriva. | Ninguém dentro do sistema; o preço do BTC vem de fora. |
| **NIV (Nivônio, Nv)** | A unidade de conta e reserva sênior — a moeda calma que você usaria para guardar valor e fazer contas. Resgate em cerca de 1 dia, sem vencimento. | Quem cunha posta o capital que apanha primeiro no cofre; o uso paga spread e demurrage (seção 4). |
| **VOL** | O colchão que morre primeiro. É a tranche júnior: quando o BTC cai, a perda cai nela antes de tocar a NIV. Em troca do risco, ela sobe mais quando o BTC sobe. | O detentor da VOL. É ele quem financia a calma com o próprio risco. |
| **sNIV** | Poupança travada: você trava NIV por 30 dias e recebe rendimento. | A taxa paga pelo tomador (o spread). |
| **bNIV** | Título de contração de 90 dias: você trava capital antes da crise e compra desconto nela, ajudando a encolher a oferta quando a moeda está abaixo do ponto focal. | Você, que trava o capital; ganha se o desconto se fechar. |
| **NIV-g** | A versão de pagamento da NIV: transferir é instantâneo por canal; resgatar tem teto, com fila e desconto declarado quando a fila alonga. Separar "transferir rápido" de "resgatar rápido" evita corrida. | O provedor do canal (LSP), com capital próprio cunhado contra BTC; o hub é não-custodial. |
| **Kc** | Compromisso pré-crash negociável de 30 dias e termômetro público do custo da proteção: o preço dele mostra quanto custa se proteger. Não é fonte de capital — a preço justo, ele nasce negativo como investimento. | Orçamento fixo de 0,208% de Q/ano (Q é o tamanho do sistema; seção 4). A cobertura encolhe no estresse: 2,34% de Q em calma, 0,23% de Q em pânico — proteção pró-cíclica declarada, nunca pilar de solvência. |

[Adendo 2026-12-17: o tampão do Kc é 0,378% de Q. Em linguagem
simples: imagine um cofrinho de reserva que você enche aos poucos,
em tempos calmos, para aguentar 90 dias de pânico — é um
estoque-alvo de reserva, não cobertura instantânea (ele não aparece
pronto na hora da crise) nem custo anual. Encher esse cofrinho com
o resíduo inteiro leva ~8,8 anos calmos na rota barata a Q=38×P
(8,71 anos com o resíduo preciso de 0,0434% de Q/ano). O número
vigente vive em `params_v1.py` (`kc_tampao_90d_sigma100`,
reconciliado em 2026-12-17 06:12 sob o orçamento de 0,208% de
Q/ano; o valor anterior, 0,3654% de Q, era do orçamento antigo).
Nenhuma fatia muda de veredito.]

Agora a parte técnica, para você conferir os números:

- **Massa (razão de colateral, CR):** NIV, sNIV, bNIV e NIV-g têm
  CR = 1,5 — para cada unidade emitida, 1,5 de valor em BTC travado à
  cotação do momento. Abaixo de CR = 1,5 começa liquidação gradual por
  grade pré-assinada a frio (espaçamento de 2% em R, 16 transações por
  cofre, bônus de liquidação de 10%). A VOL tem massa 0,25: ela é fina
  de propósito, porque a função dela é absorver, não durar.
- **Carga (senioridade):** NIV/sNIV/NIV-g são +1 (sênior), VOL é −1
  (júnior), bNIV e Kc são 0. A ordem de perda é: capital de quem
  cunhou → reserva → VOL → só no fim, corte (haircut) no sênior.
- **Beta ao BTC** (quanto a peça tende a acompanhar o retorno do BTC no
  modelo): BTC 1,00; NIV/sNIV/NIV-g 0,10; bNIV 0,05; VOL 2,20. Repare:
  **todos os betas são ≥ 0**. Não existe "antipartícula" interna que
  ganhe quando o BTC cai — a absorção é por morte ordenada (VOL
  primeiro), não por hedge. Isso é limite declarado da v1: a peça de
  beta negativo (INV) ficou fora porque exigiria uma venue externa.
- **Resgate da VOL só do excedente** acima da espessura-alvo do colchão.
  Resgate instantâneo do pool da VOL foi testado e reprovou: a fuga da
  VOL contamina a NIV. Colchão que pode fugir na crise não é colchão.
- **Operadores** (quem mantém a engrenagem): identidade persistente,
  stake travado que pode ser cortado mediante prova externa de controle
  comum, teto de grupo k = 7, com M = 21 operadores. A detecção
  estatística de controle comum foi medida e se mostrou ineficaz — por
  isso a prova exigida é externa, não estatística.

---

## 3. Fiat só termômetro — o que isso significa na prática

Quando você vir um número em dólar neste projeto, leia assim: "medido
com a régua do dólar, variou X". Nunca leia "a meta é valer X dólares".
O sistema não promete resgate em fiat, não guarda fiat de lastro e não
ajusta nada para perseguir uma cotação cambial. O ponto focal da NIV é
interno (preço de resgate R que se move devagar), e é justamente aí que
mora a pergunta mais difícil do projeto — a deriva de longo prazo sem
âncora externa — fechada em 2026-12-17 como desenho com hipótese
nomeada (denominação rolante trimestral a par; seção 7), juiz é a
observação real pós-v1.0.

Na demonstração que você vai rodar, aparece um "índice-termômetro" que
começa em 100 e cai para 50 ou 20. Aquilo não é preço de moeda nenhuma:
é uma régua externa declarada para o choque ficar visível. Nenhum preço
de NIV ou VOL é inventado ali — nem em lugar nenhum deste projeto.

---

## 4. Quem paga a estabilidade

Estabilidade não é grátis. Dito sem rodeio, quem financia é **a demanda
pela própria estabilidade**: o tomador que paga spread para cunhar e o
detentor que aceita rendimento baixo para ficar na unidade calma. Não é
a VOL (ela absorve choque, não paga a conta do dia a dia) e não é
rendimento do colateral.

Os termos, traduzidos:

- **Spread:** a diferença entre o que o tomador paga e o que a poupança
  (sNIV) recebe. É essa diferença retida que paga as contas.
- **Demurrage:** uma taxinha sobre o saldo parado, como um aluguel da
  calma. Há um teto declarado aceitável de 0,1% por horizonte.
- **Q e P:** Q é o tamanho total do sistema (em unidades); P é o pool
  cortável dos operadores, P = 56,32 unidades. Custos fixos (operadores,
  hub) só diluem quando Q cresce.
- **Escala mínima Q = 38 × P:** abaixo disso, o custo fixo não dilui e o
  demurrage necessário passaria do teto de 0,1% — ou seja, o sistema
  nasceria precisando de subsídio declarado. A conta derivada é
  Q = 38 × 56,32 = 2.140,16 unidades (o valor de referência herdado,
  2.142, difere por arredondamento e está registrado como tal).
- **Piso permanente:** mesmo com Q infinito, sobra um custo que não
  dilui (Kc, canal): 0,217% de Q/ano na rota barata, 0,322% de Q/ano na
  régua estável. A calma tem preço mínimo para sempre; quem prometer
  zero está escondendo a conta.

A conta congelada, na escala mínima Q = 38 × P, em % de Q por ano:

| Linha | Rota barata (canal pela régua de BTC emprestado) | Régua estável (canal mais caro) |
|---|---|---|
| Spread retido (cenário sNIV) | 0,366 | 0,366 |
| Custo total (operadores + hub + Kc 0,208 + canal) | 0,323 | 0,427 |
| **Resíduo** | **+0,043** (sobra pouco) | **negativo** (o spread só cobre a partir de Q ≈ 91 × P) |

E a condição escondida atrás do spread de 0,366%: ele exige que 30,8%
de Q esteja emprestado no cenário de mercado cheio. Se a poupança
precisar pagar a régua estável de 3,8%/ano para atrair gente, a fatia
emprestada exigida sobe para 54,6% — impossível com utilização de 50%.
Traduzindo: **a conta fecha no papel sob uma condição de demanda que
ninguém mediu**. Demanda real não foi medida; o que existe é condição
quantificada + limite declarado. Nunca leia isso como "vai adotar".

A condição simultânea completa a Q = 38 × P (mercado-cheio) é: share
emprestado ≥ 27,11% de Q para cobrir o custo (30,76% para o
spread-alvo de 0,366%), depósito sNIV ≥ 54,22% de Q e float NIV-g de
3% de Q do LSP. E um custo não cabe: âncora on-chain mensal a essa
escala custa 0,210% de Q/ano, mais que o resíduo de 0,043% — âncora
rara (cabem 2,47 transações/ano) é a regra nesta escala. Some ainda o
buffer zero: cunhar a CR = 1,5, sendo 1,5 também o limiar de
liquidação, significa que uma queda de 10% já liquida 37,5% da dívida
e paga bônus de 3,75% de Q, custo fora do ledger anual.

---

## 5. Como rodar do zero (só Python da biblioteca padrão)

Você precisa de **Python 3.10 ou mais novo** (a conferência deste manual
foi feita em Python 3.12.3) e de nada mais para os três comandos abaixo:
nenhuma biblioteca externa, nenhum `pip install`, nenhuma rede, nenhum
estado prévio. [Precisão do conselho de 8 cadeiras, 2026-12-17: a suíte completa
`run_tests.py` era 62/62 na árvore e 61/62 numa cópia só da pasta do simulador;
correção 2026-12-17 (tarde): com o fixture de choques dentro da pasta e
os testes do pontuador forward, é 68/68 na árvore E em cópia limpa só
da pasta do simulador (conferido executando) — e
`forward_emulado.py`/`test_forward_emulado.py` importam `numpy`. Os três
comandos abaixo não dependem disso.] Eles não gravam estado do mundo simulado e não tocam
em dinheiro de verdade — porque não há dinheiro de verdade aqui.

Abra um terminal e rode, um de cada vez. Se a pasta em que você já
está contém o arquivo `hard_demo.py`, você já está na pasta certa:
pule o `cd`. Se você está na raiz do repositório, entre com o `cd`. A pasta tem mais de 200 arquivos de
laboratório: ignore todos os outros por enquanto — você só precisa
dos três comandos abaixo, e **não rode** `run_continuous.py` (ele
avança o estado persistente do mundo simulado).

```bash
cd simulator   # a partir da raiz do repositório
python3 --version
python3 hard_demo.py
python3 params_v1.py
python3 run_tests.py
```

O que cada um faz:

- `python3 hard_demo.py` — a demonstração de um comando: emissão contra
  BTC sobrecolateralizado, choque declarado de −50% absorvido pela VOL,
  resgate em BTC, conservação contábil e o limite honesto em −80%. Se
  algum critério reprovar, o comando termina com código de erro (1) e
  diz REPROVOU — ele foi feito para poder falhar na sua frente.
- `python3 params_v1.py` — imprime a tabela de parâmetros congelados da
  v1, cada número com data e origem, mais as conferências derivadas e a
  Tabela Bitiódica v1. É a fonte dos números deste manual. A saída é
  técnica e sem acentos (nomes internos como `stake_operador_s_linha`,
  `franquia`, `sigma`): você não precisa entender linha a linha, só
  conferir as três linhas de conferência citadas abaixo (elas vêm
  antes da Tabela Bitiódica e dos parâmetros ausentes, não no fim
  da saída). Ela
- `python3 run_tests.py` — roda toda a suíte de testes usando só a
  biblioteca padrão (sem precisar de pytest) e imprime a contagem. Se
  nenhum teste for encontrado, ele reprova de propósito: "passou vazio"
  não é aprovação.

**Não rode** `run_continuous.py` só para olhar: ele grava e avança o
estado persistente do mundo simulado. Para olhar sem tocar em nada, os
três comandos acima bastam.

### Saídas reais conferidas ao escrever este manual (2026-12-17)

Resumo fiel do que os comandos imprimiram nesta máquina, com
`Python 3.12.3`. Os tempos de execução variam; os vereditos, não.

**Aviso antes do resultado (conselho de 8 cadeiras, 2026-12-17):** a demo abaixo roda
a cobertura de **400%**, não ao CR 1,5 do desenho da SPEC — onde um
−50% rápido já corta o sênior (haircut de 7,6% da face; −75% rápido,
57,7%). "−50% e NIV intacta" é evidência da demo a 400%, nunca do
desenho a CR 1,5.

`python3 hard_demo.py` terminou com código 0 e:

```text
1. Emissão: tomador trava 4 BTC (índice-termômetro 100, pool = 400
   unidades internas) e emite 100 NIV. Cobertura = 400%. A VOL
   representa o residual júnior de 300 unidades.
2. Tentativa recusada: emitir 200 NIV contra os mesmos 4 BTC daria
   cobertura de 200%, abaixo dos 400% exigidos — o sistema recusa.
3. Choque declarado: o índice do BTC cai 50% (100 -> 50). ... A VOL cai
   de 300 para 100 (absorveu a perda inteira de 200); o crédito sênior
   da NIV segue 100, haircut = 0%.
4. Resgate: um detentor queima 25 NIV e recebe 0.50 BTC ... a VOL
   continua valendo 100 unidades — resgatar não drena o colchão.
5. Conservação: entraram 4.00 BTC; há 3.50 BTC no pool + 0.50 BTC
   resgatados. Valor do pool (175) = sênior (75) + VOL (100).
6. Limite honesto: ... choque de -80% (índice 100 -> 20) ... A VOL zera
   primeiro (0) e só então a NIV sofre haircut de 20%.
7. Conferência cruzada com vol_tranche.py ... -50% -> haircut sênior
   0%, NAV da VOL 0.333; -80% -> haircut 20%, VOL zerada = sim.

Veredito por critério pré-registrado:
  C1 PASSOU — emissão só com cobertura >= 400% (e recusa abaixo disso)
  C2 PASSOU — choque de -50% absorvido inteiro pela VOL, NIV intacta
  C3 PASSOU — resgate em BTC sem drenar a VOL
  C4 PASSOU — conservação de BTC e de valor em todo passo
  C5 PASSOU — limite honesto: -80% zera a VOL antes do haircut da NIV
  C6 PASSOU — conferência cruzada com vol_tranche.py bate

RESULTADO: PASSOU em todos os critérios.
```

`python3 params_v1.py` terminou com código 0. As linhas de conferência
que você deve procurar na saída (antes da Tabela Bitiódica) são:

```text
Derivado: Q = 38 x P = 38 x 56.32 = 2140.16 unidades (Q_ref herdado
2142, diferenca de arredondamento).
Derivado: residuo rota barata a Q=38xP = spread 0.366 - total 0.323 =
0.043% de Q/ano.
Conferencia: retido herdado 4,47 - 3,28 = 1,19 pp. OK
```

`python3 run_tests.py` terminou com código 0 e a última linha foi:

```text
68/68 testes passaram (tempo varia; eram 62/62 antes do pontuador forward)
```

(testes individuais listados um a um — incluindo os de falência
do nanocosmo — mais 16 testes da suíte do alarme de operadores,
contados na mesma linha. Se a contagem que você vir for maior que
esta, o manual está atrasado em relação ao código: o que importa é
todos passarem, com código de saída 0.)

---

## 6. Como ler a saída sem se enganar

- **"Cobertura de 400%" na demo × "CR = 1,5" na especificação.** Não é
  contradição, são coisas diferentes: a demo usa um pool simplificado
  com colchão grosso (400 de pool para 100 de NIV; a VOL é os 300 de
  residual) para a tranche absorvendo ficar visível. O CR = 1,5 da
  especificação é o limiar do cofre de cunhagem abaixo do qual começa a
  liquidação gradual. Não misture os dois números — e não leve o número
  da demo para o desenho: na crise integrada do desenho real (CR = 1,5,
  `crise_integrada.py`, emenda v1.1 da SPEC), um tombo rápido de −50%
  já gera bad debt de 6,50% de Q **assumindo uma reserva de crise de 25% de Q que o ledger nunca acumulou — sem ela, 19,00% de Q** (haircut de 7,6% da face restante no cenário com reserva) e
  −75% rápido gera 49,60% de Q. O "−50% sem haircut" é só da demo a
  400%. Haircut sênior em crash severo rápido é regra declarada da
  v1.1, não acidente.
- **Haircut** é o corte no crédito sênior: haircut de 20% significa que
  cada NIV só resgata 80% do que deveria. Na demo ele só aparece depois
  que a VOL zera — essa é a ordem prometida, e o critério C5 existe para
  mostrar onde o mecanismo quebra, não só onde funciona.
- **Conservação** é a checagem de que nada nasce do nada: BTC que entrou
  = BTC no pool + BTC resgatado; valor do pool = crédito sênior + VOL.
  Se um dia isso falhar, o resto da saída não vale nada.
- **Índice 100 → 50 → 20** é o termômetro externo do choque declarado,
  não preço de moeda. Os choques de −50% e −80% são hipóteses escolhidas
  para estressar a aritmética, ancoradas em nada além da declaração.
- **PASSOU** significa "a aritmética bateu com os critérios fixados
  antes de rodar". Critério pré-registrado é o que impede a gente de
  mover a trave depois de ver o resultado. Não significa "funciona no
  mundo".
- **Origem de cada parâmetro** no `params_v1.py`: leia a linha
  "origem:" embaixo de cada número. "Declarado" e "herdado" não são
  "medido" — a seção seguinte detalha.

---

## 7. O que os números provam — e o que não provam

### O que está provado, no nível local

- A **aritmética do mecanismo** sob hipóteses declaradas: emissão só com
  cobertura, VOL absorvendo antes da NIV, resgate em BTC sem drenar o
  colchão, conservação em todo passo e o ponto exato de quebra (−80%
  zera a VOL e só então corta a NIV em 20%), com conferência cruzada
  na mesma identidade de tranche (não são dois códigos independentes).
- A **conta de quem paga** fecha no papel na rota barata e na escala
  mínima (resíduo de +0,043% de Q/ano), e não fecha na régua estável
  abaixo de Q ≈ 91 × P. As duas metades importam.
- O desenho v1 está **congelado e executável**: especificação e
  parâmetros com os mesmos números, testes rodando com um comando,
  limites escritos em vez de escondidos.

### O que não está provado — limites declarados

- **Adoção real:** ninguém usa, ninguém comprou, ninguém precificou.
  Adoção como unidade de conta é condição quantificada (seção 4), não
  fato. É limite pós-v1.0: não se prova localmente.
- **Liquidez:** sem mercado, não há profundidade, spread de negociação
  nem garantia de comprador para a VOL numa crise atravessando a
  família inteira. O cenário integrado foi executado
  (`crise_integrada.py`): VOL sem comprador não drena o pool, mas
  também não recapitaliza — a −50% rápido sobra bad debt de 6,50% de Q
  para o sênior no cenário com a reserva de 25% de Q nunca acumulada;
  sem ela, 19,00% de Q. Liquidez real segue não provada.
- **Deriva longa sem âncora:** fechada em 2026-12-17 como desenho com
  hipótese nomeada (reajuste trimestral a par, comp 0,328%/ano se a taxa
  aprender a deriva; sem aprendizado volta a ~1,040%/ano). Se o ponto
  focal segura a unidade por anos segue não provado: comportamento de
  dias é termômetro, não evidência de década.
- **Forward de 30 dias:** os critérios pré-registrados são NIV dentro de
  ±5% em 30 dias reais, zero bad debt e VOL absorvendo pelo menos 3× a
  variação da NIV, medidos só para a frente a partir do marco zero
  (2026-12-13). O horizonte de 30 dias **vence em 2027-01-12** — desde
  2026-12-17 07:18 -03, por ordem do autor do projeto, é leitura de observação
  pós-v1.0 (não portão): não se antecipa nem se finge, e qualquer
  "estabilidade comprovada em 30 dias reais" antes dessa data seria
  mentira. A v1.0 fechou pelo desenho/motor/simulação; o mercado real
  segue alimentando o nanocosmo daqui para frente, com leituras em
  2026-12-23 (10 dias) e 2027-01-12 (30 dias).
- **Taxas herdadas, não remedidas:** tomador 4,47%/ano, sNIV 3,28%/ano
  no mercado cheio (retido de 1,19 ponto percentual), régua estável
  3,8%/ano e régua de BTC emprestado 0,31%/ano vêm de 2026-12-13 e
  estão rotuladas assim em `params_v1.py`. Elas precificam cenários
  declarados; remedí-las pode mover o ledger inteiro.
- **Bootstrap abaixo da escala mínima:** abaixo de Q = 38 × P não há
  pagador identificado; a v1 declara a escala mínima em vez de fingir
  nascimento grátis. Quem financiaria o começo é pergunta aberta.
- **Beta negativo:** sem peça interna que ganhe na queda do BTC
  (conservação não deixa inventar pagador). A rota seria perpétuo
  inverso em venue externa — dependência de fora, pós-v1.0 por desenho.
- **Sem dinheiro real:** tudo acima é desenho,
  simulação e teste. Testnet, mainnet, piloto
  e qualquer dinheiro real dependem de decisão expressa futura. Mesmo
  completa, a v1 prova um desenho coerente, executável e atacado
  localmente — não prova adoção, liquidez nem estabilidade no mundo.

---

## 8. Se você quiser continuar lendo

Nesta ordem:

1. `SPEC-v1.md` — a especificação congelada da família v1, com regras de
   cunhagem, resgate, contração, liquidação e os buracos declarados.
2. `../../simulator/params_v1.py` — os parâmetros vigentes, executável, com data e
   origem de cada número.
3. `../../simulator/hard_demo.py` — o código da demonstração, com os critérios C1–C6
   escritos no topo, antes de qualquer resultado.
4. `SIMULADOR.md` — o mapa da pasta do simulador e os demais comandos, incluindo os
   avisos sobre o que grava estado.

E lembre da frase que resume a família: **LIV guarda, VOX fala, ARK
sobrevive, NIV nivela** — nivelar, aqui, é a promessa que ainda precisa
sobreviver ao tempo real, à deriva longa e à pergunta de quem paga.

## Glossário mínimo

- **Bad debt**: dívida que sobra quando o colchão (VOL + reserva) não
  cobre a perda; o critério do projeto é zero, medido — nunca escondido.
- **NAV da VOL**: valor líquido de cada unidade da VOL depois de pagar
  o crédito sênior da NIV.
- **pp**: pontos percentuais (de 3% para 4% é +1 pp, não +1%).
- **Horizonte**: o período de contabilidade das taxas internas
  (demurrage, custo do operador); na emenda v1.1 da SPEC (2026-12-17),
  horizonte = ano — é só assim que o ledger fecha (correção do
  integrador em 2026-12-17: este glossário dizia "não é um dia nem um
  ano", contra a emenda).
- **Delta (δ)**: a taxa de demurrage sobre o estoque de NIV que paga
  os operadores quando não há tomador pagando.
- **Venue externa**: uma bolsa/plataforma de fora do sistema; depender
  dela é limite declarado, não parte do núcleo.
- **LSP**: provedor de liquidez do canal de pagamento (quem põe o
  capital próprio do canal; nunca custodia o seu).
