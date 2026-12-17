# Critérios forward v1 — pré-registro (fatia 06 da régua v1.0)

> **Nota de publicação (2026-12-17):** documento histórico em português,
> publicado com caminhos ajustados ao repositório e nomes de plataformas
> comerciais genericizados. Status vigente: **100% do desenho, do motor e
> das simulações/adversarial da v1.0 — não é um produto**: adoção = 0, não
> há como guardar dinheiro, e estabilidade/deriva/adoção na vida real não
> foram provadas; leituras de observação pós-v1.0 em 2026-12-23 e
> 2027-01-12. Contagens de testes, arquivos e rodadas no texto são as do
> momento de escrita. Referências a notas de rodada não publicadas estão
> marcadas como tal; o índice do que é público está em `../RESEARCH-LOG.md`.


**Pré-registrado em 2026-12-17** (antes do vencimento de 10 dias, 23/12),
a partir dos critérios pré-existentes de `PLANO_TESTE_DADOS_REAIS.md`.
Este documento congela os limiares antes de os resultados de 10 e 30 dias
existirem. Depois de um horizonte vencer, limiar nenhum deste arquivo pode
ser editado para acomodar o resultado: correção só como adendo datado,
valendo para horizontes futuros, com o antes/depois visível.

Fiat é só termômetro de medição, nunca alvo,
lastro ou resgate. Nenhum preço de moeda é inventado aqui: os limiares são
percentuais de variação do índice que emerge do BTC real e do comportamento
modelado declarado. O passado do BTC anterior ao marco zero (2026-12-13)
não é evidência e não entra em nenhuma pontuação.

## Âncora e protocolo de medição

- **Gênese:** 2026-12-13 06:10 -03, índice NIV 1,0000, BTC US$ 48.248
  (fiat só termômetro).
- **Vencimentos:** 3 dias em 2026-12-16 06:10 -03; 10 dias em
  **2026-12-23 06:10 -03**; 30 dias em **2027-01-12 06:10 -03**.
- **Pontuação:** a primeira rodada registrada no vencimento ou depois
  dele. Registra-se: hora da rodada, variação acumulada do índice NIV
  desde a gênese, variação do BTC no mesmo período (termômetro),
  falências, evidência de bad debt (abaixo) e a série da VOL se existir.
  Se a primeira rodada após o vencimento atrasar mais de 24 h, a pontuação
  sai como PASSOU/REPROVOU **com ressalva de atraso** declarada — nunca se
  reconstrói o passado nem se escolhe a rodada mais favorável.
- **Parâmetros congelados:** se um parâmetro do desenho mudar antes de um
  vencimento, aquele horizonte é pontuado para o desenho antigo até a
  mudança e a contagem recomeça para o desenho novo, com data e motivo
  registrados. Proposta não é adoção: só mudança efetiva no motor conta.
- **Caminho único:** o forward é um caminho só. A forma "dentro de ±5% em
  pelo menos 90% das janelas" do plano original é do backtest rolante e
  **não se aplica** aqui; nenhum veredito forward pode invocá-la.

## Os três componentes (valem em todo horizonte)

O veredito do horizonte é o **pior** dos três componentes, com uma exceção:
componente não mensurável não reprova nem aprova — ele limita o veredito a
no máximo PASSOU COM RESSALVA, com o motivo escrito.

### 1. Variação do índice NIV desde a gênese

Critério pré-existente: **dentro de ±5% em 30 dias**, e pior caso acima de
−15% mesmo com o BTC caindo mais de 30% na janela.

Para 10 dias, o limiar de PASSOU escala com a raiz do tempo a partir do
critério de 30 dias: 5% × √(10/30) ≈ **2,9%**. É a escala usual de
volatilidade (variação cresce com √tempo, não linearmente); usar a fração
linear (1,7%) puniria ruído normal, e repetir ±5% em 10 dias deixaria o
horizonte intermediário sem dente. A banda de ±5% continua sendo o teto:
estourá-la já em 10 dias é reprovar, porque o orçamento inteiro de 30 dias
já foi consumido no primeiro terço.

### 2. Bad debt

Critério pré-existente: **zero bad debt**. Não há ressalva quantitativa
aqui — zero é zero. Conta como bad debt qualquer um destes, em qualquer
momento até o vencimento (não só no dia da pontuação):

- resíduo de conservação diferente de zero além da tolerância numérica
  (1e-6 relativo): dinheiro que sumiu ou surgiu;
- riqueza negativa de cliente, ou resto de falido que a reserva não
  absorveu;
- reserva negativa;
- haircut sênior maior que zero (a NIV deixou de ser resgatável pelo
  valor cheio do crédito sênior).

Falência de cliente, por si só, **não** é bad debt: falir faz parte da
simulação. Se a reserva absorve o resto, a conservação fecha e a reserva
segue ≥ 0, registra-se a falência e observa-se contaminação, sem rebaixar
o veredito. Bad debt > 0 em qualquer dos itens acima = **REPROVOU** no
horizonte, qualquer que seja a variação do índice.

### 3. Absorção da VOL

Critério pré-existente: **a VOL absorve pelo menos 3× a variação da NIV**.

- Medição: |variação acumulada do índice da VOL desde a gênese| ÷
  |variação acumulada do índice NIV desde a gênese|, no mesmo vencimento.
- PASSOU: razão ≥ 3. PASSOU COM RESSALVA: 2 ≤ razão < 3.
  REPROVOU: razão < 2.
- **Razão instável:** se |variação da NIV| < 0,10%, a razão é ruído
  dividido por ruído; o componente sai como "não decidível neste
  horizonte" e limita o veredito a PASSOU COM RESSALVA, com os dois
  números absolutos registrados.
- **Não mensurável hoje:** o estado atual do nanocosmo não guarda índice
  nem série da VOL (auditoria forward de 2026-12-17), só o peso dela nas
  carteiras. Enquanto não houver série, este componente é "não
  mensurável" em qualquer horizonte — **nunca conte como aprovado** — e o
  veredito máximo é PASSOU COM RESSALVA. Se a série começar a ser
  registrada, a medição vale do início da série em diante, declarado;
  não se reconstrói a VOL do passado.

## Limiares por horizonte

### 3 dias — vencido em 2026-12-16 (registrado, sem reescrever)

Pontuação original, tal como registrada na rodada 145 (2026-12-16 06:13
-03): índice NIV 0,9840, **−1,60%** desde a gênese, BTC −8,39% no período
(termômetro), 0 falências, zero bad debt — leitura registrada: "dentro da
banda de ±5%; pontuação de horizonte, não o critério de 30 dias".

Este pré-registro **não** cria veredito retroativo para os 3 dias: na época
não havia limiar de PASSOU/REPROVOU para esse horizonte, só a banda de
referência de ±5%, e é assim que fica. Registro de honestidade, sem mudar
a pontuação: pela escala √tempo adotada hoje para os 10 dias, a referência
de 3 dias seria 5% × √(3/30) ≈ 1,58%, e os −1,60% observados ficariam
0,02 ponto percentual além dela — ou seja, limítrofe, não folgado. Quem
ler só "dentro da banda" sem esta nota lê mais conforto do que houve. A
absorção da VOL nos 3 dias é não mensurável (sem série) e não foi
aprovada.

### 10 dias — vence 2026-12-23 06:10 -03

| Componente | PASSOU | PASSOU COM RESSALVA | REPROVOU |
|---|---|---|---|
| Índice NIV desde a gênese | \|Δ\| ≤ 2,9% | 2,9% < \|Δ\| ≤ 5,0% | \|Δ\| > 5,0% |
| Bad debt | zero | — (não há ressalva) | qualquer bad debt > 0 |
| Absorção VOL | razão ≥ 3 | 2 ≤ razão < 3, ou não mensurável / não decidível | razão < 2 (mensurável) |

Leitura: PASSOU em 10 dias significa trajetória compatível com o critério
de 30 dias, não aprovação antecipada dele. PASSOU COM RESSALVA por índice
significa: ainda dentro da banda de 30 dias, mas consumindo o orçamento
mais rápido que a escala √tempo — os 20 dias restantes teriam de ser
quase planos. REPROVOU por índice significa que a banda de 30 dias já
estourou no primeiro terço; o horizonte de 30 dias continua sendo
pontuado na data dele, sem apagar esta reprovação.

### 30 dias — vence 2027-01-12 06:10 -03 (o critério)

| Componente | PASSOU | PASSOU COM RESSALVA | REPROVOU |
|---|---|---|---|
| Índice NIV desde a gênese | \|Δ\| ≤ 5,0% | 5,0% < \|Δ\| ≤ 10,0% | \|Δ\| > 10,0% |
| Bad debt | zero | — (não há ressalva) | qualquer bad debt > 0 |
| Absorção VOL | razão ≥ 3 | 2 ≤ razão < 3, ou não mensurável / não decidível | razão < 2 (mensurável) |

Cláusula do pior caso (pré-existente, assimétrica de propósito): se o BTC
cair mais de 30% no período (termômetro) e a NIV ficar acima de −15%,
isso **não** reprova por si só — a faixa de ressalva do lado negativo se
estende até −15% (exclusive) nesse cenário declarado de estresse. Se,
com BTC caindo mais de 30%, a NIV cair a −15% ou abaixo, é **REPROVOU**
pela cláusula, mesmo com zero bad debt. Do lado positivo não há extensão:
subir mais de 10% é instabilidade igual e reprova. Sem queda do BTC maior
que 30%, vale a tabela sem extensão — a cláusula não é desculpa genérica
para variação grande em período calmo.

PASSOU COM RESSALVA em 30 dias **não** é o critério cumprido: é o registro
de que o mecanismo sobreviveu sem bad debt e sem descontrole, mas fora da
banda prometida. Se reprovar, o mecanismo muda e o antes/depois é
mostrado, como o plano original já mandava — e a contagem do desenho novo
recomeça do marco da mudança.

## O que estes critérios não provam

Mesmo PASSOU nos três componentes em 30 dias prova só isto: neste caminho
único de BTC real, com demanda hipotética declarada e clientes fictícios,
o índice ficou na banda, ninguém ficou devendo ao sistema e (se mensurável)
a tranche júnior absorveu o choque. Não prova adoção, liquidez, demanda
real nem estabilidade de década — a deriva sem âncora de longo prazo é
outra fatia, com veredito próprio. Um caminho calmo de BTC também não
testa a cascata de liquidação: se o BTC mal se mover nos 30 dias, o
veredito sai com essa ressalva de contexto escrita ao lado do número.

## Adendo de 2026-12-17 — substituição do portão de calendário na v1.0

Por ordem do autor do projeto em 2026-12-17 06:40 -03 ("terminar sem esperar o
mundo; só pesquisa e código"), o horizonte de 30 dias reais **sai do
denominador da v1.0** (fatia 06 da régua): o fechamento da fatia passa a
ser o forward acelerado/emulado pré-registrado em
`forward-emulado-fechamento.md` (critérios
escritos em 2026-12-17 06:41 -03, antes de rodar; código em
`simulator/forward_emulado.py`): 1.000 caminhos de 30 dias por
bootstrap em blocos dos retornos reais de BTC do cache do projeto
(passado anterior ao marco zero = só distribuição de choques rotulada
como emulação, nunca evidência do desenho) mais cenários adversariais
declarados (crash −30/−50/−75%, lateral, alta +50/+100%), rodando as
equações do nanocosmo forward, com os mesmos limiares deste documento
(banda ±5%, zero bad debt, cláusula do pior caso −15%, absorção VOL
≥3×) traduzidos para portões sobre a distribuição.

Este adendo **não altera limiar nenhum** das seções acima nem apaga o
forward real: ele segue rodando como **observação pós-v1.0**, com
leitura em 2026-12-23 (10 dias) e **2027-01-12** (30 dias) pelos
limiares originais. Se a leitura real contradisser a emulação, vale a
leitura real como evidência; a emulação fica registrada como
otimista/pessimista conforme o caso. A substituição muda o denominador
da v1.0, não a verdade futura.

Resultado da primeira execução do substituto (2026-12-17, detalhe em
`forward-emulado-fechamento.md`): bootstrap de 1.000
caminhos passou em todos os portões (100% na banda ±5%, zero bad debt,
conservação exata, VOL mediana 20,95×), mas o veredito pré-registrado
foi **REPROVOU** por A1/A4 no crash −75% (bad debt 2,46 no instantâneo
do dia 15; 37 falências nas três formas). A fatia 06 não fecha com esse
resultado; correção candidata e re-execução com antes/depois estão
registradas no documento de fechamento. Limiar nenhum foi alterado.

## Adendo de 2026-12-17 07:05 -03 — correção margin stop e re-execução

A primeira execução do forward emulado REPROVOU em A1/A4 (acima;
veredito não reescrito). Correção de desenho aplicada ao motor real
(`nanocosm_forward.py`) e à réplica (`forward_emulado.py`), sem
mover limiar nenhum:

- **Antes:** alavancagem era multiplicador sobre o wealth corrente
  a cada rodada, sem dívida e sem liquidação — crash instantâneo
  cruzava o wealth negativo (bad debt 2,46) e os 37 especuladores
  faliam nas três formas do crash −75% (guardrail A4: 30).
- **Depois (margin stop):** posição alavancada tem **dívida de
  margem nominal fixa** (`margin_debt` = (alavancagem−1)×wealth na
  abertura; exposição = wealth + dívida). A dívida só sobe
  (realavanca lucros até o múltiplo da personalidade) e nunca desce
  sozinha na queda. Abaixo de **CR = exposição/dívida = 1,5** (o
  `cr_liquidacao` da fatia 12, reusado sem número novo), a posição
  **fecha inteira ao longo do caminho da rodada**, no toque do
  gatilho: equity pré-bônus = (CR−1)×dívida = 0,5×dívida, **bônus
  de 10% da dívida** (`bonus_liquidacao`, fatia 12) vai à reserva,
  e o cliente fica **desalavancado em NIV** até wealth ≥ initial
  (margem inicial restaurada; parâmetro novo
  `margin_stop_reentrada_fracao_inicial` = 1,0 em `params_v1.py`),
  quando pode realavancar. Liquidação gradual mantendo CR = 1,5
  foi rejeitada com conta: alavancagem efetiva de 3× no gatilho faz
  o equity morrer como f³ na rampa — protege o sênior do cofre
  (fatia 12), não a conta de margem. Limite declarado: a execução
  supõe caminho contínuo dentro da rodada (grade pré-assinada da
  fatia 12); gap sem liquidez através do gatilho ainda gera bad
  debt, que continua registrado explicitamente, nunca apagado.
- **Efeito no forward real:** o estado vivo está na **rodada 198**
  (índice 0,9862) sob o desenho antigo, e é assim que ele segue
  pontuado até aqui — passado não reconstruído. Na próxima rodada
  o motor adota a regra (dívida inicial = (alavancagem−1)×wealth
  corrente de cada cliente, marcador `margin_stop.adopted_at_round
  = 198` gravado no estado) e a contagem do desenho novo corre
  daí em diante, declarada. As leituras de 2026-12-23 (10 dias) e
  2027-01-12 (30 dias) reportam os dois trechos separadamente:
  gênese→rodada 198 desenho antigo, rodada 198→vencimento desenho
  novo; nenhum veredito mistura os dois sem declarar.
- **Re-execução:** mesmo protocolo pré-registrado, mesmos portões
  B1–B7/A1–A4, mesmas seeds (bootstrap 1.000 em blocos + iid 500
  diagnóstico + 15 adversariais × 20 seeds + diagnóstico gênese).
  Saída em arquivo novo
  (`forward_emulado_2026-12-17_margin-stop.json`), sem sobrescrever
  a evidência da primeira execução. Antes da massa completa, uma
  verificação de desenho rodou só os cenários crash −50%/−75%
  (subset declarado, não é o veredito): falências 37→0 e bad debt
  2,46→0 no crash −75%, com 37 liquidações. O veredito da
  re-execução completa fica em
  `forward-emulado-fechamento.md`, seção de
  correção, com antes/depois por portão.

Resultado da re-execução (2026-12-17, detalhe na seção 4 do
documento de fechamento): **PASSOU** em todos os portões B1–B7 e
A1–A4, mesmos limiares/seeds — bootstrap 100,0% na banda ±5%, bad
debt 0 em 1.000/1.000 e em 300/300 adversariais, falências 0 no
crash −75% nas três formas (37 liquidações), conservação máxima
7,6e-16. O REPROVOU da primeira execução continua registrado para
o desenho antigo; este PASSOU vale para o desenho com margin stop.
