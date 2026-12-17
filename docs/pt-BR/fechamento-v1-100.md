# Fechamento da v1.0 — NIV/BitChem (2026-12-17)

Nenhum dinheiro real. Fiat só
termômetro; nenhum preço de moeda inventado.

## Rótulo inseparável (conselho de 8 cadeiras, 8/8 cadeiras)

> **100% do desenho, do motor e das simulações/adversarial da v1.0, na
> régua redefinida pelo autor do projeto em 2026-12-17. Ainda não é um produto:
> ninguém usa, adoção = 0, não há como guardar dinheiro, e
> estabilidade/deriva/adoção na vida real não foram provadas — são
> observação pós-v1.0 com dados reais de mercado (leituras 2026-12-23 e
> 2027-01-12); reprovação nessa observação reabre o desenho.**

Nunca "terminado/pronto" sem esse rótulo. Conselho de 8 cadeiras (ata não publicada): 7 SIM condicionado a este rótulo,
1 NÃO à palavra "terminado" (usuário comum). Sem o rótulo, os votos
viram não.

## Como fechou hoje

- Ordem do autor do projeto 07:18 -03 revogou o portão forward de 30 dias como
  fatia da v1.0. Fatia 06 fechada por forward emulado pré-registrado
  (forward-emulado-fechamento.md); fatia 08 por denominação rolante com
  reajuste trimestral a par, comp 0,328%/ano vs 1,020% sem desenho
  (deriva-fechamento.md) — desenho com hipótese nomeada (aprendizado da
  taxa), não âncora de μ provada.
- Suíte: **62/62** na árvore completa (conferido executando
  `run_tests.py`); **61/62** numa cópia só de `simulator/`
  (depende do cache `btc_real_365d.json`); forward emulado importa
  `numpy`. Declarado no MANUAL. [Publicação: com o cache dentro de
  `simulator/` e os testes do pontuador, a suíte publicada é 68/68
  em cópia limpa — ver `../RESEARCH-LOG.md`.]
- Mercado real permanente: rodadas de pesquisa avançam o nanocosmo a cada
  ≥25 min com preço real registrado (registro forward não publicado).
  Rodada 199 em 2026-12-17 10:19 UTC: BTC US$ 45.257,56 (exchange de referência
  BTC/USDT via feed de mercado, cotação 10:18:06 UTC), NIV index 0,9868,
  300 vivos, 0 falências, bad debt 0.

## Números que viajam em par / declarações obrigatórias

- Crise: bad debt **6,50% de Q** a −50% rápido **assume reserva de
  crise de 25% de Q que o ledger nunca acumula** (~581 anos ao resíduo
  inteiro); **sem ela, 19,00% de Q**. Sempre os dois juntos.
- Resíduo penhorado várias vezes: os mesmos +0,043% de Q/ano (a 38×P)
  financiam, em cálculos separados, reserva de crise, subsídio da
  deriva, tampão do Kc e âncoras — não somáveis. Dividido igualmente, o
  teto do subsídio da deriva a 38×P cai de 13,1% para ~3,3% de Q.
  Cascata única do resíduo = primeiro item pós-v1.0.
- Adoção = 0; ψ (prazo/desconto de saída do resgate) sem número;
  haircut sênior por regra em crash rápido: 7,6% da face a −50%,
  57,7% a −75%.
- Demo "−50% e NIV intacta" roda a cobertura 400%, não ao CR 1,5 do
  desenho. Aviso no MANUAL antes do resultado.

## Gatilhos de reabertura pré-registrados (antes dos dados)

Leituras de observação: 2026-12-23 06:10 -03 (10 dias) e
2027-01-12 06:10 -03 (30 dias), limiares em
criterios_forward_v1.md, dois trechos de desenho separados.
Reabre o desenho se: D realizado > 0,583%/ano; custo de reajuste
> 0,015%/reajuste; > ~1 salto de regime de μ em 5 anos; ou as métricas
de falsificação da ata de risco do conselho de 8 cadeiras (não publicada) (β realizado com intervalo,
slippage de liquidação, ledger realizado, aprendizado/saídas do CRTP)
reprovarem. Sem reescrever a régua depois de ver os dados.

## Bloqueios para qualquer passo externo (pauta v1.1)

Ataques 1, 2, 4, 5 e 7 do red team (premium/oráculo sem fonte; captura
de operadores; corrida de resgate sem regra; jogo no CRTP; reserva
nunca enchida) e a linha vermelha do engenheiro (núcleo único, oráculo
especificado, stake proporcional com unbonding, custódia mapeada,
grade terminal) são bloqueio para piloto/testnet com valor/mainnet/
dinheiro real — que já exigiam ordem expressa do autor do projeto de qualquer
forma. Melhorias pós-v1.0 priorizadas pelo conselho de 8 cadeiras (cascata do
resíduo, ψ com número, oráculo, operadores, buffer de cunhagem, CRTP
endurecido, núcleo único, controlador estável, primeiro usuário,
comunicação simples, desenho jurídico, taxas remedidas).

## Verificação adversarial independente (2026-12-17)

Veredito inicial: 100% limpo não se sustentava (suíte 61/62 na cópia
limpa, docs contraditórios, pagador faltante no ledger da deriva).
Correções mínimas aplicadas no mesmo dia: fixture de choques dentro de
`simulator/` (suíte do zero só com a pasta), numpy declarado,
MANUAL/RELATORIO/SPEC/README reconciliados, ledger da deriva rebaixado
a teto de subsídio com o fluxo do devedor nomeado como pauta pós-v1.0.
Clientes ocultos do estado anterior: comum 6/10, técnico 5,5/10,
apressado 5/10 — as falhas apontadas eram as corrigidas acima.
