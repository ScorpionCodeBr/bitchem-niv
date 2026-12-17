# NIV — Plano de teste com dados reais de mercado

> **Nota de publicação (2026-12-17):** documento histórico em português,
> publicado com caminhos ajustados ao repositório e nomes de plataformas
> comerciais genericizados. Status vigente: **100% do desenho, do motor e
> das simulações/adversarial da v1.0 — não é um produto**: adoção = 0, não
> há como guardar dinheiro, e estabilidade/deriva/adoção na vida real não
> foram provadas; leituras de observação pós-v1.0 em 2026-12-23 e
> 2027-01-12. Contagens de testes, arquivos e rodadas no texto são as do
> momento de escrita. Referências a notas de rodada não publicadas estão
> marcadas como tal; o índice do que é público está em `../RESEARCH-LOG.md`.


Objetivo: ver como cada moeda da família (NIV, VOL, sNIV, bNIV) se comportaria
em 1, 2, 3, 10, 20 e 30 dias, usando o mercado real do BTC — dentro da
simulação, sem dinheiro real.

## O que é real e o que é hipótese

- **Real:** preço diário do BTC (agregador público de preços, BTC/USD; fiat só como termômetro
  de medição, nunca como alvo, lastro ou resgate).
- **Hipótese declarada:** demanda pela NIV (não existe mercado real dela),
  elasticidade da demanda, rendimento da sNIV, desconto da bNIV e espessura
  da VOL. Cada número sai com a hipótese ao lado.
- **Derivadas por fórmula (por enquanto):** VOL, sNIV e bNIV são decompostas
  a partir da NIV. Viram agentes completos em rodada futura.

## Trilha 1 — Backtest rolante (passado real)

1. Baixar 365 dias de BTC real e cachear em `state/simulator_state/`.
2. Para cada horizonte (1, 2, 3, 10, 20, 30 dias), deslizar janelas pelo ano
   real e rodar o simulador com os retornos reais do BTC injetados.
3. Repetir cada janela com vários seeds de demanda.
4. Reportar por moeda: variação mediana, p10, p90, pior caso, cobertura
   mínima e janelas com bad debt. Comparar sempre com a variação do BTC na
   mesma janela (a régua honesta).

## Trilha 2 — Teste para frente (futuro real, papel)

1. A cada rodada de 30 minutos, buscar o preço real atual do BTC e registrar
   o estado da família como se ela existisse hoje.
2. Registrar a distribuição esperada para 1, 2, 3, 10, 20 e 30 dias.
3. Quando cada horizonte vencer no calendário real, pontuar previsão contra
   realizado e registrar o erro. Previsão errada corrige o modelo, não some.

## Critérios pré-registrados

- NIV: variação de 30 dias dentro de ±5% em pelo menos 90% das janelas e
  pior caso acima de -15% mesmo com BTC caindo mais de 30% na janela.
- Solvência: zero bad debt em todas as janelas reais.
- VOL: absorver pelo menos 3× a variação da NIV (senão não está absorvendo).
- Se um critério reprovar, o mecanismo muda e o antes/depois é mostrado.

## Limites honestos

- Demanda real pela NIV não existe; o teste mede o mecanismo contra o BTC
  real, não prova adoção nem estabilidade de longo prazo.
- Um ano de BTC real não contém todos os regimes; crises históricas maiores
  (2018, 2022) entram como janelas nomeadas em rodada futura.
- Nada aqui é recomendação de investimento nem promessa de preço.

## Correção do autor do projeto (2026-12-13): preço nasce do mercado real de cripto

- A NIV é derivação do bitcoin: o preço primário é cotado em BTC/satoshis
  (gênese: 1 NIV = 2.000 sats). Dólar/euro/franco são só termômetro.
- Nada de porcentagem inventada: rendimento da sNIV vem do mercado real de
  BTC emprestado (~0% a.a. nos maiores pools, agregador de dados DeFi); desconto da bNIV
  deriva da volatilidade real do BTC e da cobertura; funding real dos
  perpétuos de BTC entra como custo de hedge da reserva.
- Porcentagem no relatório é só medida de variação no horizonte, nunca
  parâmetro escolhido.

## Princípio do autor do projeto (2026-12-13)

Não inventar valores/preços das moedas. Inventar os parâmetros e as teses de
cada criptomoeda; os preços emergem do comportamento baseado no mercado real
de criptomoedas. Parâmetros que inventamos e testamos, por moeda:

- NIV: razão de colateral, teto de ajuste de R, ganhos do controlador de
  dois sinais, tamanho da reserva, regra de liquidação gradual.
- VOL: espessura da tranche júnior, fatia das taxas que ela recebe, regra de
  absorção e de recapitalização depois do choque.
- sNIV: prazo de travamento, fatia das taxas reais repassada, regra de saída.
- bNIV: vencimento, regra de leilão na crise, prioridade de pagamento.

## Soluções do mercado financeiro adaptadas (autorização do autor do projeto, 2026-12-13)

- NIV ← covered bond / Pfandbrief: pool de BTC segregado, sobrecolateralização
  obrigatória, reposição de colateral, monitor público da cobertura.
- NIV ← fundo monetário de NAV estável: taxa de liquidez em resgate massivo
  em vez de trava de resgate; liquidez mínima diária/semanal.
- VOL ← tranche júnior de securitização + ação preferencial: absorve perda
  primeiro, recebe rendimento maior, sem promessa de estabilidade.
- bNIV ← CoCo (título conversível contingente): gatilho mecânico de cobertura
  converte o título em VOL ou reduz o principal, absorvendo a crise.
- sNIV ← CDB/depósito a prazo: travamento com aviso prévio, rendimento das
  taxas reais.
- Reserva ← seguro/resseguro em camadas + facilidade permanente de banco
  central: empresta contra colateral em estresse, a preço de mercado.
- Emissão/resgate ← arbitragem de criação/resgate de ETF: participante
  autorizado mantém preço perto do valor do pool.

## Inspiração: física de partículas (autor do projeto, 2026-12-13)

BTC é a substância: matéria bariônica e vácuo quântico do sistema, o
reservatório de onde toda moeda nasce e para onde toda moeda decai no
resgate. Construir a tabela periódica das criptomoedas derivadas do BTC:

- Próton-BTC: peso sênior, estável, carga positiva — a NIV.
- Nêutron-BTC: peso neutro de amortecimento dentro do núcleo — a VOL/reserva.
- Elétron-BTC: leve, rápido, orbital de pagamento — unidade de circulação.
- Antipartícula: aniquila oferta na contração — a bNIV.
- Eixos da tabela: massa (razão de colateral), carga (senioridade), spin
  (velocidade de circulação), meia-vida (vencimento), estabilidade (volatilidade).
- Partículas instáveis são necessárias: decaem, absorvem energia do choque e
  protegem as estáveis. Liquidação é decaimento; reserva é energia de ligação.

## Nome do projeto: BitChem Project (autor do projeto, 2026-12-13)

O laboratório se chama **BitChem Project** — bitcoin + química, no espírito do
Projeto Manhattan. Dentro dele, a Tabela Bitiódica; elemento nº 1: Nivônio
(NIV, símbolo Nv). A pesquisa é executada com IA; o autor do projeto define a visão.

## Nanocosmo de clientes (autor do projeto, 2026-12-13)

Tudo hipotético "se isso, então isso ou aquilo", sempre sobre o preço real
do BTC. 300 clientes fictícios, saldos lognormais, 8 personalidades
(conservador, poupador, comerciante, tomador, especulador, arbitrador,
fundo, maximalista) alocando entre BTC, NIV, VOL, sNIV e bNIV por utilidade
declarada; preço da NIV emerge do fluxo de ordens contra o resgate interno.
Código: nanocosm.py. Novas moedas entram na tabela quando relevantes para
esses clientes. Utilidades são hipóteses declaradas, não fatos.

## Primeiro usuário: sequência, não simultaneidade (2026-12-13)

Pergunta levada ao autor do projeto; ele devolveu: pode ser 3, 2, 1 ou 0 dos três,
cenários com probabilidades, usar a imaginação, a pesquisa responde. Resposta:
1) detentor de BTC primeiro (lado da oferta; só ele pode emitir; já empresta
BTC a ~0%); 2) comerciante depois (demanda de unidade de conta; precisa de
liquidez e de alguém do outro lado); 3) poupador por último (exige confiança
e histórico). Cenários declarados como hipótese: nenhum dos três (morte por
falta de demanda, como a uma moeda reflexiva histórica), só detentor (cofre estável de nicho),
detentor+comerciante (moeda de nicho funcional, mais provável se funcionar),
os três (moeda forte, exige anos de histórico sem quebra).

Correção do autor do projeto (2026-12-13): o que muda entre os cenários é quanto
dinheiro fictício cada tipo de cliente coloca. No nanocosmo, cada cliente já
tem saldo próprio e aloca fração diferente; os estágios de adoção (detentor
de BTC → comerciante → poupador) entram como pesos de entrada ao longo do
tempo, não como presença/ausência binária.

Caixa pessoal (autor do projeto, 2026-12-13): cada cliente tem caixa próprio com
valor inicial distinto; ganhos e perdas acumulam nele; dinheiro não surge
do nada. Nanocosmo registra initial/pnl/peak/max_dd por cliente e afirma
conservação (soma dos pesos = 1) a cada dia.

Falência (autor do projeto, 2026-12-13): agente econômico pode falir e sair do jogo.
Nanocosmo: caixa abaixo de 15% do inicial = falência, resto vai para a
reserva, cliente para de operar. Alavancagem declarada: especulador 1,8×,
tomador 1,4×, maximalista 1,2×. No ano real (BTC -46%), zero falências;
especulador perdeu 67,8% e foi quem chegou mais perto.

## Marco zero: hoje para frente (autor do projeto, 2026-12-13)

O projeto começou hoje; o passado do Bitcoin não importa. Backtests com
dados históricos deixam de ser evidência — no máximo, cenário de estresse
declarado como hipotético. O nanocosmo oficial é o forward
(nanocosm_forward.py): gênese congelada no BTC real de 2026-12-13
(US$ 48.248 no termômetro, 06:09 -03), 300 clientes com caixa pessoal, e
cada rodada avança pelo retorno real do BTC desde a rodada anterior.
Horizontes 1/2/3/10/20/30 dias serão medidos quando o tempo real passar.

Histórico vivido (autor do projeto, 2026-12-13): amanhã os clientes terão 1 dia de
histórico do BTC, e assim sucessivamente. A memória dos clientes é só o que
viveram desde a gênese; volatilidade percebida e expectativas devem migrar
das réguas declaradas para o histórico vivido conforme ele acumula.
