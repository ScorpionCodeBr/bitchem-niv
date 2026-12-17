# NIV — simulador da tese

Moeda nivelada, lastro em BTC sobrecolateralizado, sem derivação de fiat
(fiat só como termômetro externo). LIV guarda, VOX fala, ARK sobrevive,
NIV nivela.

Prova de conceito de pesquisa (research proof of concept). Nada aqui é contrato, mainnet ou
dinheiro real.

**Estado (2026-12-17): 100% do desenho, do motor e das
simulações/adversarial da v1.0, na régua redefinida pelo autor do projeto.
Ainda não é um produto: ninguém usa, adoção = 0, e
estabilidade/deriva/adoção na vida real não foram provadas — são
observação pós-v1.0 com dados reais de mercado (leituras 2026-12-23 e
2027-01-12).** Registro completo:
`fechamento-v1-100.md`.

## Comece por aqui: demonstração de um comando

```bash
cd simulator        # a partir da raiz do repositório
python3 hard_demo.py
```

Sem rede, sem estado prévio, termina em menos de 1 segundo. Você vê a
emissão contra BTC sobrecolateralizado (cobertura de 400%), a tranche
júnior VOL absorvendo um choque declarado de -50%, o resgate em BTC, a
conservação contábil e o limite honesto (choque de -80% zera a VOL e só
então a NIV sofre haircut de 20% — números da demo a 400%, não do
desenho CR = 1,5 da SPEC, onde −50% rápido já dá bad debt de 6,50% de Q
**assumindo uma reserva de crise de 25% de Q que o ledger nunca acumulou;
sem ela, 19,00% de Q**). No fim, veredito PASSOU/REPROVOU por
critério pré-registrado no próprio script; se algo reprovar, o comando
sai com código 1.

Requisito: Python 3.10 ou mais novo (testado em 3.12.3). Nenhuma
biblioteca externa é necessária para a demo nem para o simulador.

## Modelo

- Lastro em BTC sobrecolateralizado; resgate em BTC.
- Fiat entra só como índice externo de medição (preço/volatilidade/deriva).
- Preço interno de resgate `R` (BTC/moeda) flutua devagar.
- Controlador ajusta juros de emissão e rendimento de travamento conforme
  prêmio/desconto do mercado contra o preço interno.
- Reserva de seguro em BTC recompra em desconto forte.
- Liquidação gradual quando a cobertura enfraquece.
- VOL é a tranche júnior: o residual do pool depois do crédito sênior da
  NIV; é ela que absorve a queda do BTC antes de qualquer haircut.

Variantes comparadas: `tracking` (R persegue o mercado em BTC/moeda),
`reflexive` (R cai com prêmio), `fixed` (R fixo, controle) e `unbacked`
(sem lastro, contração por promessa futura).

## Outros comandos

Todos a partir de `simulator/`, na raiz do repositório:

```bash
python3 simulator.py --paths 20       # Monte Carlo reduzido (~meio minuto)
python3 simulator.py --paths 200      # Monte Carlo completo: vários
                                      # minutos e um JSON grande na tela
python3 run_continuous.py --days 30   # avança o mundo persistente
python3 run_tests.py                  # suíte completa (68 testes; forward emulado usa numpy)
```

Atenção a dois pontos que já quebraram na prática:

- A suíte é `run_tests.py` (68/68); só o forward emulado importa
  `numpy` — o resto é biblioteca padrão (não use pytest; ele não vem com o Python e não
  cobre a suíte inteira).
- `run_continuous.py` **grava estado**: ele cria/atualiza
  `state/simulator_state/` na raiz do repositório e avança
  o mundo persistente a cada execução. Não rode se você só quer olhar;
  para olhar sem tocar em nada, use `hard_demo.py` ou `simulator.py`.

O estado local gerado fica em `state/` na raiz (fora do controle de
versão). O estado vivo do projeto não é publicado: rodar `init` ou
`run_continuous.py` cria um caminho novo, seu — não reproduz as leituras
forward do projeto. BTC e demanda são processos sintéticos declarados
no código; os resultados testam o mecanismo sob hipóteses, não provam
adoção nem estabilidade real.

## Mapa da pasta (para você não se perder)

A pasta `simulator/` acumula muitos scripts de experimento das rodadas de pesquisa
(alarm_*.py, escrow_*.py etc. — cada um testa uma tese pontual e imprime
o próprio resultado). O núcleo que você precisa para entender o motor:

| Arquivo | O que é |
|---|---|
| `hard_demo.py` | Demonstração de um comando, em português claro |
| `simulator.py` | Motor principal (variantes, cenários, Monte Carlo) |
| `vol_tranche.py` | Tranche júnior VOL e regimes de resgate/fuga |
| `nanocosm.py` / `nanocosm_forward.py` | Clientes fictícios alocando entre as moedas; o cache `btc_real_365d.json` vai junto em `simulator/`, mas o estado forward vivo não é publicado — `nanocosm_forward.py` exige argumento e cria estado próprio em `state/` |
| `run_continuous.py` | Avança o mundo persistente (grava estado, ver acima) |
| `test_simulator.py` / `test_hard_demo.py` | Testes |
| `leitura_forward.py` | Pontuador determinístico das leituras 10d/30d (limiares pré-registrados; antes do vencimento não pontua; ensaio só com `--ensaio`) |
| `run_tests.py` | Suíte completa (68 testes), um comando; forward emulado usa numpy |
| `SPEC-v1.md` (nesta pasta de documentos) | Especificação congelada da família v1 (+ emenda v1.1) |
| `params_v1.py` | Parâmetros vigentes, cada número com data e origem |
| `MANUAL.md` (nesta pasta) | Manual em português para leitor não-programador |
| `RELATORIO-CONSOLIDADO-v1.md` (nesta pasta) | Relatório consolidado do projeto |

## Experimentos arquivados — limite honesto

Os cerca de duzentos scripts de experimento (`alarm_*.py`, `escrow_*.py`,
`c_deriva*.py` etc.) são publicados como evidência de pesquisa: cada um
declara hipótese, âncoras e critério no topo do arquivo. Nem todos rodam
do zero numa cópia limpa. Muitos leem um snapshot do estado do nanocosmo
(`state/simulator_state/nanocosm_forward.json`) ou de outro experimento —
e o estado vivo não é publicado —, e alguns gravam o JSON de saída sem
criar a pasta antes. Antes de rodar um experimento arquivado, crie
`mkdir -p state/simulator_state` na raiz e leia o topo do arquivo: se ele
lê estado prévio, o resultado depende do snapshot que você fornecer, e
não é a reprodução da rodada original. O que roda do zero e é a prova
executável do pacote: `hard_demo.py`, `run_tests.py` (68/68), `params_v1.py`,
`simulator.py`, `crise_integrada.py` e `adocao_pagador_v1.py` (estes dois
gravam JSON em `state/`). `forward_emulado.py` usa o cache de BTC publicado
e `numpy`. Ver `../RESEARCH-LOG.md`.
