# Auditoria de fechamento — 18 fatias fechadas do NIV/BitChem v1.0

> **Nota de publicação (2026-12-17):** documento histórico em português,
> publicado com caminhos ajustados ao repositório e nomes de plataformas
> comerciais genericizados. Status vigente: **100% do desenho, do motor e
> das simulações/adversarial da v1.0 — não é um produto**: adoção = 0, não
> há como guardar dinheiro, e estabilidade/deriva/adoção na vida real não
> foram provadas; leituras de observação pós-v1.0 em 2026-12-23 e
> 2027-01-12. Contagens de testes, arquivos e rodadas no texto são as do
> momento de escrita. Referências a notas de rodada não publicadas estão
> marcadas como tal; o índice do que é público está em `../RESEARCH-LOG.md`.


Data: 2026-12-17 (manhã, -03). 
Método: clientes ocultos/adversarial rápidos reavaliando as fatias
01–05, 07, 09–20 contra os critérios de `A-regua-v1.md` — nenhuma
fecha no papel. Executado de verdade: suíte, demo em cópia limpa,
scripts de evidência (crise/adoção/alarme), injeção de falha na
suíte, leitura do estado forward sem avançar, cruzamento de números
SPEC × MANUAL × RELATÓRIO × README × params_v1.py × código.
Correções corrigíveis foram aplicadas na hora, com regressão.

## Comandos executados (saída resumida)

- `python3 run_tests.py` → `51/51 testes passaram` (0,47 s), exit 0.
  Repetido após as correções desta auditoria: 51/51 (0,75 s), exit 0.
- Cópia limpa temporária (só o código, sem `__pycache__`,
  sem estado prévio): `python3 simulator/hard_demo.py` →
  C1–C6 PASSOU, exit 0, 0,07 s; `params_v1.py` exit 0;
  `run_tests.py` 51/51 exit 0. Os três comandos do manual rodam do
  zero sem estado prévio, como o manual promete.
- Injeção de falha na cópia limpa (teste `assert 1 == 2` anexado):
  suíte foi a 51/52 com exit 1; restaurado o arquivo, 51/51 exit 0.
  A suíte falha de verdade — não é vácua. Varredura AST dos
  `test_*.py`: nenhum teste sem assert (250 asserts no total).
- `python3 crise_integrada.py` → −50% rápido bad debt 6,50% de Q,
  −75% rápido 49,60%, sem reserva 19,00%, CR mínimo p/ zero
  1,63/3,66, conservação por assert OK — bate com SPEC emenda v1.1,
  manual e relatório. (O script grava seu JSON de evidência em
  `state/simulator_state/`, por desenho dele.)
- `python3 adocao_pagador_v1.py` → ledger com pagador por linha,
  conservação OK; custo sem âncora 0,323% vs spread 0,366%
  (resíduo +0,043%), piso 0,217%/0,322%, condição simultânea
  27,11%/54,22%/3%, âncora mensal 0,210% não cabe (2,47 tx/ano) —
  bate com os documentos.
- `python3 alarm_panel.py` e `alarm_option_a.py` → corte de 11 com
  prova, mediana volta aos honestos (2000 sats/NIV), conservação
  True; pool cortado 56,37 (ver falha F-A abaixo).
- `python3 simulator.py --paths 2` duas vezes na cópia limpa:
  md5 idêntico (`8d01e1aa…`), 30 linhas — determinístico, stdlib
  puro (grep sem numpy/requests/urllib no núcleo).
- Estado forward lido sem avançar: rodada 198, 300 clientes vivos,
  0 falências, NIV 0,9862, pesos somam 1,0 (min/max
  0,9999999999999998/1,0000000000000002), histórico por rodada só
  desde a rodada 190 (limite já declarado).

## Falhas achadas e corrigidas nesta auditoria

- **F-A (fatia 19, média):** S = 5,12 e N = 45 (jurados da apelação)
  viviam como literais em `alarm_option_a.py`, fora de
  `params_v1.py` — o "arquivo único" tinha buraco declarado só em
  comentário. E P = 56,32 (= 11 × S) era confundível com o corte
  líquido de 11 provados, 56,37 (= 11 × S′ − X), sem explicação em
  lugar nenhum. Correção: `stake_base_s` e `apelacao_jurados_n`
  entraram em `params_v1.py` com data/origem, o alarme passou a
  lê-los de lá, a origem de `pool_cortavel_p` agora distingue os
  dois números, e `test_params_migration.py` ganhou asserts
  anti-divergência dos três fatos. Regressão: 51/51.
- **F-B (fatias 01/18, média):** o corpo da `SPEC-v1.md` ainda dizia
  "cascata integrada é trabalho aberto (fatia 12)" e "cenário
  integrado ainda não. Aberto (fatia 11)" — frases vencidas pela
  emenda v1.1 no mesmo arquivo, sem ponteiro. Correção: ponteiros
  datados "[Superado pela emenda v1.1…]" nas duas frases, sem
  reescrita silenciosa.
- **F-C (fatias 13/16, média — resíduo da F1/F3 dos clientes
  ocultos):** o manual mandava procurar as linhas de conferência de
  `params_v1.py` "no fim da saída" (hoje vêm antes da Tabela
  Bitiódica e dos parâmetros ausentes) e não trazia a condição
  simultânea de adoção (27,11%/54,22%/3%), a âncora mensal que não
  cabe nem o buffer zero do CR = 1,5. Correção: texto ajustado e
  parágrafo novo na seção 4 com os três números.
- **F-D (fatia 20, baixa):** `RELATORIO-CONSOLIDADO-v1.md` tinha
  trechos vencidos fora da nota de consistência: "49/49" na tabela
  de fatias, espessura-alvo listada como parâmetro ausente, "o
  forward ainda lê literais" e próximos passos 3/5 já cumpridos.
  Correção: trechos atualizados com registro da auditoria.
- **F-E (fatia 13/16, baixa — resíduo da F2):** o mapa da pasta no
  `README.md` não listava `run_tests.py`, `SPEC-v1.md`,
  `params_v1.py`, `MANUAL.md` nem o relatório. Correção: linhas
  adicionadas.

## Ressalvas que NÃO foram corrigidas (limites, não maquiagem)

- Scripts de evidência de cenário (`crise_integrada.py`,
  `adocao_pagador_v1.py`) ainda têm literais declarados próprios
  (CR inicial, cobertura Kc 2,34%/0,23%, reserva 25%, utilização
  50%) em vez de ler tudo de `params_v1.py`. São hipóteses de
  cenário rotuladas no código e os números batem hoje, mas se um
  parâmetro mudar eles envelhecem em silêncio. O núcleo
  (simulador/forward/alarme) lê de params; a evidência, nem sempre.
- Reserva de 25% de Q segue hipótese de cenário sem tamanho/fonte
  congelados; apelação N = 45 segue sem pagador no ledger; ψ,
  fonte do premium e ponto focal/EMA seguem sem número. Tudo
  declarado na SPEC/params — é limite da v1, não claim escondida.
- Forward: histórico por rodada só desde a rodada 190; critério
  "VOL ≥ 3× NIV" embutido na fórmula (22×). O forward executa o
  modelo, não prova o cofre — declarado na emenda v1.1.
- `run_tests.py` usa lista manual de módulos: teste novo fora da
  lista não roda (risco já registrado pelos clientes ocultos).

## Veredito fatia a fatia (18 fechadas reavaliadas)

| Fatia | Veredito | Evidência desta auditoria |
|---|---|---|
| 01 Spec congelável | **FECHADA** (com F-B corrigida) | SPEC-v1.md datada/versionada + emenda v1.1 com changelog; elementos, regras e parâmetros reconstruíveis sem as rodadas |
| 02 Tabela Bitiódica v1 | **FECHADA** | `params_v1.py` imprime a tabela com os mesmos números da SPEC; buracos como limites declarados |
| 03 Motor do zero | **FECHADA** | Cópia limpa sem estado: demo/testes/params exit 0; simulator determinístico (md5 idêntico), stdlib puro; nanocosmo exige estado, declarado no README |
| 04 Testes | **FECHADA** | Um comando, 51/51; injeção de falha → exit 1; nenhum teste vácuo (AST); cobre invariantes, falência, opção A, anti-divergência de params |
| 05 Forward íntegro | **FECHADA com ressalva** | Estado lido: rodada 198, 300 vivos, 0 falências, pesos conservados; ressalva: histórico só desde a 190, VOL≥3× embutido — integridade sim, prova do cofre não |
| 07 Alarme opção A | **FECHADA** | Máquina de estados + painel M=21 executados; corte de 11, falsa acusação e grupo ≤k nos testes; prova externa é entrada declarada, não verificada pelo módulo (declarado); N=45 sem pagador é limite |
| 09 Adoção | **FECHADA como condição** | `adocao_pagador_v1.py` executado: condição simultânea quantificada + limite "demanda não medida" em SPEC/manual/relatório; nunca "vai adotar" |
| 10 Quem paga | **FECHADA com ressalva grave** | Ledger executável, pagador por linha, piso e escala mínima batem; ressalva: fecha num ponto com taxas herdadas de 13/12, âncora mensal não cabe, reserva e júri de apelação sem fonte — limites declarados, não linhas escondidas |
| 11 Crise VOL sem comprador | **FECHADA** | `crise_integrada.py` executado, números idênticos aos documentos; VOL sem comprador não drena nem recapitaliza; reserva 25% é hipótese declarada |
| 12 Liquidação/bad debt | **FECHADA** | Waterfall escrita e executada: −50% rápido 6,50% de Q com reserva de 25% nunca acumulada (19,00% sem ela), −75% 49,60%, haircut sênior como regra declarada v1.1, CR p/ zero 1,63/3,66 |
| 13 Manual PT-BR | **FECHADA** (com F-C/F-E corrigidas) | Manual revisado contra a saída real; comandos conferidos na cópia limpa; demo 400% × CR 1,5 explicado |
| 14 Aceitação como usuário | **FECHADA** | Aceitação só-manual registrada (7,5/10) + esta auditoria refez o caminho do zero em cópia limpa sem travar |
| 15 Adversarial | **FECHADA** | 12 ataques A1–A12 sobre a spec congelada, correções aplicadas via emenda v1.1/adendos; esta auditoria não achou ataque novo além de defasagem documental (F-B) |
| 16 Clientes ocultos | **FECHADA** | 3 personas, 6,3/10, falhas com evidência; F1/F2 corrigidas e reverificadas, resíduo F3 corrigido nesta auditoria (F-C) |
| 17 Demo de um comando | **FECHADA** | `hard_demo.py` na cópia limpa: 0,07 s, C1–C6, exit 0, sem rede/estado; limite 400% ≠ desenho declarado na demo, README, manual e SPEC |
| 18 Auditoria de claims | **FECHADA com ressalva** | 24 claims rastreadas, 11 rebaixadas, correções aplicadas; esta reauditoria achou 5 defasagens novas (F-A–F-E), todas corrigidas — claim apodrece com o tempo, auditoria não é permanente |
| 19 Parâmetros versionados | **FECHADA com ressalva** (F-A corrigida) | Arquivo único com data/origem por número; núcleo lê dele com teste anti-divergência; ressalva: scripts de evidência de cenário ainda têm literais declarados |
| 20 Relatório consolidado | **FECHADA** (com F-D corrigida) | Relatório único consistente com SPEC/manual após correções; snapshot do forward datado (rodada 194/195 no texto, estado vivo já na 198) |

## Conta

Nenhuma das 18 fatias reabriu. **90% (18/20) se sustenta — mas só
sob as definições da régua**: fatias 09/10/11/12 fecham como
condição quantificada + regra/limite declarado, não como fato do
mundo; 05/18/19 fecham com ressalva registrada acima. Restam 06
(calendário: 10 dias em 2026-12-23, 30 dias em 2027-01-12) e 08
(deriva sem âncora, sem veredito). Mesmo a 100%, a v1.0 prova
desenho coerente, executável e atacado localmente — não adoção,
liquidez nem estabilidade no mundo.
