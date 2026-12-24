# BitChem Project — NIV

**Uma moeda independente e nivelada, lastreada em Bitcoin
sobrecolateralizado — sem derivar de nenhuma moeda estatal.**

A NIV é o elemento nº 1 da Tabela Bitiódica: o *Nivônio* (Nv), primeiro
elemento do BitChem Project, um laboratório de moedas derivadas do
Bitcoin cujas diferenças criam funções monetárias novas.

**NIV nivela.**

> **Estado honesto (2026-12-17): 100% do desenho, do motor e das
> simulações da v1.0, na régua redefinida — NÃO é um produto.** A
> adoção é zero, não há como guardar dinheiro nela, e estabilidade,
> deriva de longo prazo e adoção no mundo real não foram provadas. Isso
> será julgado pela observação pós-v1.0 com dados reais de mercado, com
> leituras pré-registradas em **2026-12-23** e **2027-01-12**; se
> falhar, o desenho reabre. A leitura de 10 dias foi pontuada em
> 2026-12-24 como **PASSOU COM RESSALVA**: índice NIV −0,61% desde a
> gênese, zero bad debt, razão de absorção da VOL 18,569 desde a
> rodada 198 — com atraso declarado de 26,7 horas (a primeira rodada
> após o vencimento foi a 278, porque o loop de observação estava
> pausado) e ressalva de caminho calmo do BTC (|ΔBTC| < 5% não testa
> a cascata de liquidação). Relatório pontuado completo:
> `docs/pt-BR/leitura-forward-10d-2026-12-23.md`. A leitura de 30
> dias, em **2027-01-12**, continua pendente. Nada aqui é contrato, mainnet ou dinheiro
> real, e nada aqui é recomendação de investimento.

English: [README.md](README.md)

## O problema

As stablecoins de hoje, em geral, pegam a estabilidade emprestada da
moeda estatal: um token que promete valer um dólar herda o emissor do
dólar, a inflação dele, a jurisdição dele e o botão de congelamento
dele. A pergunta do BitChem é mais estreita e mais difícil: **uma moeda
consegue ficar nivelada por si só, lastreada apenas em Bitcoin, sem
derivar de nenhum fiat?**

Aqui, fiat é só termômetro. Preços em dólar servem para *medir*
volatilidade, deriva e queda de fora — nunca como alvo, nunca como
lastro, nunca como promessa de resgate.

## O que é a NIV

- **Lastro:** Bitcoin sobrecolateralizado. A NIV é emitida contra BTC
  travado e resgatada em BTC.
- **Lastro não é peg:** o preço interno de resgate `R` (BTC por moeda)
  flutua devagar. A NIV não promete valer uma quantidade fixa de BTC,
  de dólares nem de qualquer outra coisa.
- **Controlador:** os juros de emissão e o rendimento de travamento se
  ajustam conforme o prêmio ou desconto do mercado contra o preço
  interno de resgate.
- **VOL, a tranche júnior:** o residual do pool depois do crédito
  sênior da NIV. É a VOL que absorve a queda do Bitcoin primeiro; a NIV
  só sofre haircut depois que a VOL zera.
- **Reserva de seguro** em BTC, liquidações graduais e admissão de
  operadores com identidade persistente e stake travado cortável (a
  detecção estatística de controle comum foi medida e se mostrou
  ineficaz, então a defesa fica na admissão; teto de grupo k = 7).
- **Uma família, não uma moeda só:** a Tabela Bitiódica explora
  elementos derivados por eixos como tranche de risco, prazo e curva
  interna de juros, velocidade de resgate, rendimento e títulos de
  contração — na hipótese de que é a distinção entre os elementos que
  cria um sistema monetário.

Preço nunca é inventado aqui. O projeto inventa parâmetros e teses; os
preços precisam emergir do comportamento real do mercado. A simulação
oficial roda para frente desde a gênese, em 2026-12-13, sobre o preço
real do Bitcoin — backtest histórico é material de aprendizado, não
evidência.

## O que existe de verdade

- Especificação v1 congelada e conjunto de parâmetros, cada número com
  data e origem (`docs/pt-BR/SPEC-v1.md`, `simulator/params_v1.py`).
- Motor de simulação funcionando: variantes do mecanismo, cenários de
  Monte Carlo, tranche VOL, liquidação gradual e controladores
  (`simulator/simulator.py`, `simulator/vol_tranche.py`).
- O **nanocosmo**: 300 clientes fictícios com caixas pessoais distintas
  e personalidades, alocando entre as moedas inventadas sobre o preço
  real do Bitcoin. Dinheiro não surge do nada; ganhos e perdas acumulam
  por cliente, e um cliente pode falir e sair do jogo
  (`simulator/nanocosm.py`, `simulator/nanocosm_forward.py`).
- Leituras forward pré-registradas, com pontuador determinístico que se
  recusa a pontuar antes do vencimento (`simulator/leitura_forward.py`).
- Centenas de experimentos de pesquisa nomeados — cada script testa uma
  tese e imprime o próprio veredito — além do relatório consolidado da
  v1 e de um registro de pesquisa honesto (`docs/RESEARCH-LOG.md`).
- Uma passada adversarial que encontrou e corrigiu falhas reais na
  própria evidência do simulador, e fatias que **reprovaram com
  números** e estão registradas como reprovação, não escondidas.

## Como rodar

Requer Python 3.10 ou mais novo. A demo e o núcleo do simulador usam só
a biblioteca padrão; a suíte completa usa também `numpy` nos testes do
forward emulado.

Demonstração de um comando — sem rede, sem estado prévio, menos de um
segundo:

```bash
python3 simulator/hard_demo.py
```

Você vê a emissão contra BTC sobrecolateralizado (cobertura de 400% na
demo), a tranche júnior VOL absorvendo um choque declarado de −50% com
o crédito sênior intacto, o resgate em BTC, a conservação contábil em
cada passo e o limite honesto: a −80%, a VOL zera primeiro e só então a
NIV sofre haircut de 20%. Cada critério está pré-registrado no próprio
script; se algum reprovar, o comando sai com código 1.

Suíte completa de testes:

```bash
python3 simulator/run_tests.py
```

Monte Carlo reduzido:

```bash
python3 simulator/simulator.py --paths 20
```

Atenção: `run_continuous.py` e os scripts do nanocosmo **gravam estado
local** em `state/` (fora do git), e alguns experimentos arquivados
esperam retratos de estado que não foram publicados. A demo, a suíte de
testes e o núcleo do simulador rodam num clone limpo.

## Limites, ditos com clareza

- **A solvência é a parte forte; deriva e adoção não estão provadas.**
  Sem âncora em fiat ou em bens, a deriva de longo prazo é o gargalo
  aberto, e uma fatia de deriva reprovou com números (custo de
  ambiguidade de 1,020%/ano, 9,4× o residual livre).
- Número de crise vem em pares: na crise integrada do desenho v1, a bad
  debt de **6,50% assume uma reserva de 25% que nunca foi acumulada;
  sem essa reserva, é 19,00%**. Cite os dois ou nenhum.
- Os clientes do nanocosmo são fictícios. Demanda real, liquidez real,
  preço de mercado real da NIV ou da VOL e comportamento de pessoas de
  verdade em crise continuam sem observação.
- Não há contrato, nem desenho de custódia provado em produção, nem
  auditoria de terceiros, nem ticker verificado para lançamento.

## Um convite

Esta ideia é publicada como quem joga uma mensagem ao mar. Se você pode
construir o que falta — uma implementação de custódia e emissão, uma
defesa melhor contra a deriva, uma revisão adversarial independente ou
um experimento de mercado real — a especificação, os parâmetros, o
motor, as reprovações e os critérios pré-registrados estão todos aqui
para começar. O primeiro passo útil é o menor passo capaz de provar que
o desenho está errado.

## Licença

MIT. Veja [LICENSE](LICENSE).
