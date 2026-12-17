"""BitChem/NIV — parametros vigentes v1 (congelado em 2026-12-17).

Arquivo unico de parametros da fatia 19 da regua v1.0
(docs/pt-BR/A-regua-v1.md). Cada numero carrega
data e origem. Mudanca de parametro = nova versao deste arquivo e da
SPEC-v1.md, com changelog — nunca reescrita silenciosa.

Regras que valem para todos os numeros abaixo:
- Projeto de pesquisa. Nada aqui e preco de moeda inventado:
  preco emerge de BTC real e de comportamento modelado declarado.
- Fiat e so termometro, nunca alvo, lastro ou resgate.
- Taxas de mercado herdadas de 2026-12-13 estao rotuladas como NAO
  REMEDIDAS. Elas precificam cenarios declarados, nao sao evidencia.

Uso:  python3 params_v1.py        # imprime a tabela congelada
      from params_v1 import PARAMS, get
Somente biblioteca padrao (stdlib), sem rede.

Adendo 2026-12-17 (rodada hard, ataques A4/A5 da auditoria
adversarial-spec-auditoria-0502.md): os coeficientes de controle que
nanocosm_forward.py ja usava como literais entraram abaixo com o valor
exato do codigo vivo, sem mudar numero nem comportamento. Eles sao
coeficientes assumidos do modelo, nao derivados nem medidos — o
forward executa esses coeficientes, nao os prova. Parametro sem
numero adotado (psi do NIV-g) fica em
PARAMETROS_AUSENTES_V1, fora de PARAMS: get() levanta KeyError para
ele, de proposito, ate haver numero decidido/derivado e registrado.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Param:
    nome: str
    valor: float
    unidade: str
    origem: str  # data + fonte; "declarado" != medido


# Rotulo comum dos coeficientes de controle do forward (A4/A5): a data
# e a do registro neste arquivo; a data em que cada literal entrou no
# codigo nao esta registrada em nanocosm_forward.py e nao e inventada
# aqui.
_ROTULO_CONTROLE = ("registrado em 2026-12-17 (rodada hard, ataques "
                    "A4/A5) a partir do literal vivo em "
                    "nanocosm_forward.py; coeficiente assumido do "
                    "modelo, não derivado nem medido")


PARAMS = (
    # --- Genesis e unidade ---
    Param("genesis_sats_por_niv", 2000, "sats/NIV",
          "2026-12-13, genesis declarada pelo autor do projeto: 1 NIV = 2.000 sats; "
          "preco primario em BTC/sats, fiat so termometro"),
    # --- Cofre / colateral ---
    Param("cr_liquidacao", 1.5, "razao de colateral (CR)",
          "simulator.py Params.liquidation_ratio; cofre CR=1,5 na sintese "
          "da camada de alarme (alarm_synthesis.py, 2026-12-16 22:13); "
          "abaixo disso, liquidacao gradual"),
    Param("bonus_liquidacao", 0.10, "fracao da face",
          "alarm_synthesis.py BONUS=0,10 (2026-12-16 22:13); grade "
          "pre-assinada a frio, espacamento 2%, 16 txs/cofre"),
    Param("espacamento_grade", 0.02, "fracao em R",
          "alarm_synthesis.py GRID_STEP=0,02 (2026-12-16 22:13)"),
    # --- Operadores (opcao A, decisao do autor do projeto 2026-12-15) ---
    Param("stake_base_s", 5.12, "unidades (S)",
          "stake base S=5,12 (q_ext=0,1, caso vinculante k=11; "
          "alarm_external_proof.py 2026-12-15 23:13, sintese "
          "2026-12-16 22:13); franquia X=S e caucao C~S derivam dele; "
          "registrado em params_v1 na auditoria de fechamento "
          "2026-12-17 (antes so vivia em alarm_option_a.py)"),
    Param("stake_operador_s_linha", 5.59, "unidades (S')",
          "S'=5,59 com franquia X=S (alarm_synthesis.py, 2026-12-16 "
          "22:13; franquia de 2026-12-16 00:13)"),
    Param("franquia_x_sobre_s", 1.0, "X = 1 x S",
          "franquia X=S: acusacao so corta acima da franquia "
          "(2026-12-16 00:13, sintese 22:13)"),
    Param("caucao_c_sobre_s", 1.0, "C ~ 1 x S (aprox.)",
          "caucao do acusador C~S (sintese 2026-12-16 22:13); valor "
          "aproximado declarado, nao medido"),
    Param("recompensa_delator_b", 0.25, "fracao do corte (b)",
          "b=0,25 ao delator; apelacao 2/3, N=45 (alarm_synthesis.py, "
          "2026-12-16 22:13)"),
    Param("teto_grupo_k", 7, "operadores (k)",
          "opcao A do autor do projeto (2026-12-15): identidade persistente + "
          "stake travado cortavel por prova externa de controle comum "
          "+ teto de grupo k=7"),
    Param("operadores_m", 21, "operadores (M)",
          "M=21, custo honesto 0,102/operador/horizonte "
          "(bitiodic_table.py, 2026-12-16 22:43)"),
    Param("pool_cortavel_p", 56.32, "unidades (P)",
          "P=56,32 = 11 x S (bitiodic_table.py 2026-12-16 22:43; "
          "tabela_v1_1.py 2026-12-17 03:13); nao confundir com o corte "
          "liquido de 11 provados, 11 x S' - X = 56,37 "
          "(alarm_option_a.py; auditoria de fechamento 2026-12-17)"),
    Param("apelacao_jurados_n", 45, "jurados externos (N)",
          "apelacao 2/3 de N=45, so com jurado externo financiado "
          "(alarm_appeal.py 2026-12-16 00:43; sintese 22:13); sem "
          "pagador no ledger (emenda v1.1 item 4); registrado em "
          "params_v1 na auditoria de fechamento 2026-12-17"),
    Param("escala_minima_q_sobre_p", 38, "Q = 38 x P",
          "escala minima para delta<=0,1%/horizonte (2026-12-16 02:13; "
          "bitiodic_table.py: 3,80%/38 = 0,10%). Q_ref herdado = 2.142 "
          "unidades (~38,03 x P, arredondamento herdado, nao exato)"),
    Param("delta_max", 0.001, "fracao/horizonte (0,1%)",
          "demurrage aceitavel declarado (bitiodic_table.py, "
          "2026-12-16 22:43)"),
    # --- Quem paga: ledger v1.1 (tabela_v1_1.py, 2026-12-17 03:13) ---
    Param("spread_retido", 0.366, "% de Q/ano",
          "cenario sNIV emergente (share emprestado 30,8% de Q no "
          "mercado-cheio, share_sniv_minimo.py 2026-12-17 04:13); "
          "condicao de demanda, demanda nao medida"),
    Param("ledger_total_q38_rota_barata", 0.323, "% de Q/ano",
          "tabela_v1_1.py (2026-12-17 03:13): a Q=38xP, rota LSP regua "
          "protocolo de lending de referência BTC; residuo +0,043% de Q/ano"),
    Param("ledger_piso_rota_barata", 0.217, "% de Q/ano",
          "piso permanente com Q->infinito, rota barata "
          "(tabela_v1_1.py, 2026-12-17 03:13)"),
    Param("ledger_total_q38_regua_estavel", 0.427, "% de Q/ano",
          "a Q=38xP com canal a 0,114% de Q/ano; spread so cobre de "
          "Q~91xP, piso 0,322% (tabela_v1_1.py, 2026-12-17 03:13)"),
    Param("kc_orcamento_fixo", 0.208, "% de Q/ano",
          "Kc 30d, taxa justa calma 8,9%/ano sobre 2,34% de Q; "
          "quantidade flutuante: cobertura 2,34% de Q (sigma 49%) -> "
          "0,23% (sigma 100%) = orcamento/taxa justa de "
          "kc_rolagem_estresse.py; corrigido 2026-12-17 06:12 (a "
          "cobertura 2,91% era do orcamento antigo de 0,259)"),
    Param("kc_tampao_90d_sigma100", 0.378, "% de Q",
          "tampao Kc reconciliado 2026-12-17 06:12 (tabela_v1_1.py): "
          "estoque-alvo de reserva para 90 dias de estresse sigma=100 "
          "sob o orcamento vigente de 0,208% de Q/ano "
          "(kc_orcamento_fixo); nao e cobertura instantanea nem "
          "custo anual. Substitui 0,3654% de Q (valor anterior, do "
          "orcamento antigo). Anos calmos para encher com o residuo "
          "inteiro a Q=38xP recalculados: rota barata residuo "
          "0,0434% de Q/ano -> 8,71 anos (0,378/0,0434; ~8,8 com o "
          "residuo arredondado 0,043); a Q=100xP residuo 0,1087 -> "
          "3,48 anos inteiro, 6,95 com metade (alocacao_residuo.py, "
          "propagado 2026-12-17 rodada hard 06:32)"),
    Param("canal_lsp_regua_lending", 0.0093, "% de Q/ano",
          "canal NIV-g L=3% de Q, capital proprio do LSP a regua protocolo de lending de referência "
          "BTC 0,31%/ano (nivg_bootstrap_canal.py, 2026-12-17 01:43)"),
    Param("canal_lsp_regua_estavel", 0.114, "% de Q/ano",
          "mesmo canal a regua estavel 3,8%/ano: 3% x 3,8% = 0,114% "
          "(2026-12-17 01:43)"),
    # --- Deriva fatia 08: denominacao rolante CRTP (2026-12-17) ---
    # Cenario central herdado C-DERIVA-1/3 (a=1%/ano, sigma=2%/ano,
    # gama=2, D=0,50%/ano), nao medicao; c_deriva_fechamento.py.
    Param("deriva_reajuste_tau_dias", 90, "dias",
          "reajuste trimestral a taxa liquidada + saida mutua a par "
          "escalonada em coortes mensais (fatia 08 fechada "
          "2026-12-17, c_deriva_fechamento.py; ordem do autor do projeto "
          "06:40: so nos e codigo, medicao real pos-v1.0)"),
    Param("deriva_comp_central", 0.328, "%/ano sobre principal denominado",
          "comp media T=5 anos no cenario central herdado; era "
          "1,020%/ano sem desenho (C-DERIVA-1), reducao de 67,9%; "
          "gap 0,635%/ano (era 2,040%/ano). Cenario declarado, "
          "nao medicao (c_deriva_fechamento.py, 2026-12-17)"),
    Param("deriva_teto_subsidiado_q38", 13.1, "% de Q",
          "f_max = residuo 0,043% de Q/ano / comp 0,328%/ano a "
          "Q=38xP; acima disso quem denomina paga premio explicito "
          "de 0,328%/ano sobre o excedente ao fundo de deriva "
          "(c_deriva_fechamento.py, 2026-12-17)"),
    Param("deriva_teto_subsidiado_q100", 33.3, "% de Q",
          "f_max = residuo 0,109% de Q/ano / comp 0,328%/ano a "
          "Q=100xP; estoque de referencia 30,8% de Q custa "
          "0,101% de Q/ano, dentro do residuo "
          "(c_deriva_fechamento.py, 2026-12-17)"),
    Param("deriva_d_max_spread", 0.583, "%/ano (divergencia D)",
          "limiar: comp central <= spread 0,366%/ano exige "
          "D<=0,583%/ano e custo de reajuste<=0,015%/reajuste; "
          "acima disso teto/premio se ajusta e o sistema segue "
          "sem pagar alem do residuo. D real nao medido: limite "
          "pos-v1.0 declarado (c_deriva_fechamento.py, 2026-12-17)"),
    # --- Betas ao BTC (formula do nanocosmo, nao inventados) ---
    Param("beta_niv", 0.10, "coef. do retorno do BTC",
          "nanocosm_forward.py: niv_ret = 0,10*r + controlador "
          "(bitiodic_table.py, 2026-12-16 22:43)"),
    Param("beta_vol", 2.20, "coef. do retorno do BTC",
          "nanocosm_forward.py: VOL = 2,20*r - 4*fee "
          "(bitiodic_table.py, 2026-12-16 22:43)"),
    Param("beta_sniv", 0.10, "coef. do retorno do BTC",
          "sNIV = niv_ret + fee*0,7 no codigo vivo do forward (correcao de "
          "origem 2026-12-17: texto anterior dizia +fee; valor beta "
          "inalterado; bitiodic_table.py, 2026-12-16 22:43)"),
    Param("beta_bniv", 0.05, "coef. do retorno do BTC",
          "bNIV = 0,5*niv_ret - fee (bitiodic_table.py, 2026-12-16 "
          "22:43)"),
    Param("beta_niv_g", 0.10, "coef. do retorno do BTC",
          "isotopo do NIV: mesma massa/carga/beta, spin de "
          "transferencia alto (spin_alto_pagamento.py, 2026-12-16 "
          "23:43)"),
    Param("espessura_alvo_vol", 0.5, "por 1,0 de face senior (33% do pool)",
          "promovida 2026-12-17 (integrador, fatia 20): espessura-alvo "
          "da VOL = equity do cofre a CR=1,5, resgate so do excedente "
          "acima disso (SPEC-v1.md, adendo do integrador 2026-12-17 "
          "05:52). Antes listada em PARAMETROS_AUSENTES_V1 como sem "
          "numero; a definicao da spec prevalece, sem numero novo."),
    # --- Taxas herdadas de 2026-12-13: NAO REMEDIDAS ---
    Param("taxa_tomador_herdada", 4.47, "%/ano",
          "HERDADA de 2026-12-13, NAO REMEDIDA (share_sniv_minimo.py, "
          "2026-12-17 04:13 reconhece); cenario, nao evidencia"),
    Param("taxa_sniv_mercado_cheio_herdada", 3.28, "%/ano",
          "HERDADA de 2026-12-13, NAO REMEDIDA; retido = 4,47-3,28 = "
          "1,19 pp (share_sniv_minimo.py, 2026-12-17 04:13)"),
    Param("regua_estavel_herdada", 3.8, "%/ano",
          "HERDADA de 2026-12-13, NAO REMEDIDA; tambem e o fee do "
          "nanocosmo (0,038/365 ao dia) e precifica o canal LSP "
          "(share_sniv_minimo.py, 2026-12-17 04:13)"),
    Param("regua_lending_btc_herdada", 0.31, "%/ano",
          "HERDADA, NAO REMEDIDA: rendimento de BTC emprestado tipo "
          "protocolo de lending de referência usado como regua barata do capital "
          "(tabela_v1_1.py, 2026-12-17 03:13)"),
    # --- Controle do forward: literais vivos de nanocosm_forward.py ---
    # Valores copiados exatamente de advance()/init(); nenhum foi
    # alterado ao entrar aqui; desde 2026-12-17 (rodada hard 06:02) o
    # forward LE estes valores daqui, com teste anti-divergencia e
    # snapshot dourado (test_params_migration.py). Todos: coeficiente
    # assumido do modelo, nao
    # derivado nem medido (ver _ROTULO_CONTROLE).
    Param("controle_rodadas_por_dia", 48, "rodadas/dia (30 min)",
          "advance(): fee = FEE_ANUAL/365/48 e controlador dividido "
          "por 48; " + _ROTULO_CONTROLE),
    Param("controle_dias_por_ano_fee", 365, "dias/ano",
          "advance(): fee = FEE_ANUAL/365/48; " + _ROTULO_CONTROLE),
    Param("controlador_ganho_ln_indice", 0.03,
          "coef. sobre ln(niv_index), antes do /48",
          "advance(): niv_ret = beta_niv*r - 0,03*ln(niv_index)/48 "
          "- 0,10*premium/48 (sinal negativo no codigo); "
          + _ROTULO_CONTROLE),
    Param("controlador_ganho_premium", 0.10,
          "coef. sobre premium, antes do /48",
          "advance(): niv_ret = beta_niv*r - 0,03*ln(niv_index)/48 "
          "- 0,10*premium/48 (sinal negativo no codigo); "
          + _ROTULO_CONTROLE),
    Param("vol_piso_retorno_rodada", -0.9, "fracao/rodada",
          "advance(): VOL = max(-0,9, beta_vol*r - fee*4), teto de "
          "perda de 90% por rodada; sem esse piso o beta linear "
          "zeraria a VOL a -45,5% de BTC e iria negativo (A5); "
          + _ROTULO_CONTROLE),
    Param("vol_coef_fee", 4, "multiplo do fee/rodada",
          "advance(): VOL = max(-0,9, beta_vol*r - fee*4); "
          + _ROTULO_CONTROLE),
    Param("sniv_coef_fee", 0.7, "multiplo do fee/rodada",
          "advance(): sNIV = niv_ret + fee*0,7; " + _ROTULO_CONTROLE),
    Param("bniv_coef_fee", 1.0, "multiplo do fee/rodada",
          "advance(): bNIV = 0,5*niv_ret - fee (coeficiente 1,0 "
          "implicito no codigo); " + _ROTULO_CONTROLE),
    # Expectativas dos clientes (exp_ret): horizonte nao declarado no
    # codigo; nao e preco nem rendimento prometido, e comportamento
    # assumido que move a adocao simulada.
    Param("exp_ret_btc", 0.10, "fracao (horizonte nao declarado)",
          "advance(): exp_ret['BTC'] = 0,10; " + _ROTULO_CONTROLE),
    Param("exp_ret_niv", 0.0, "fracao (horizonte nao declarado)",
          "advance(): exp_ret['NIV'] = 0,0; " + _ROTULO_CONTROLE),
    Param("exp_ret_vol", 0.05, "fracao (horizonte nao declarado)",
          "advance(): exp_ret['VOL'] = 0,05; " + _ROTULO_CONTROLE),
    Param("exp_ret_sniv", 0.027, "fracao (horizonte nao declarado)",
          "advance(): exp_ret['sNIV'] = 0,027; " + _ROTULO_CONTROLE),
    Param("exp_ret_bniv", 0.01, "fracao (horizonte nao declarado)",
          "advance(): exp_ret['bNIV'] = 0,01; " + _ROTULO_CONTROLE),
    # Volatilidade percebida (perceived_vol): unidade nao declarada
    # no codigo; entra na utilidade, nao e volatilidade medida.
    Param("vol_percebida_btc", 0.49, "unidade nao declarada no codigo",
          "advance(): perceived_vol['BTC'] = 0,49; "
          + _ROTULO_CONTROLE),
    Param("vol_percebida_niv", 0.17, "unidade nao declarada no codigo",
          "advance(): perceived_vol['NIV'] = 0,17; "
          + _ROTULO_CONTROLE),
    Param("vol_percebida_vol", 1.05, "unidade nao declarada no codigo",
          "advance(): perceived_vol['VOL'] = 1,05; "
          + _ROTULO_CONTROLE),
    Param("vol_percebida_sniv", 0.16, "unidade nao declarada no codigo",
          "advance(): perceived_vol['sNIV'] = 0,16; "
          + _ROTULO_CONTROLE),
    Param("vol_percebida_bniv", 0.25, "unidade nao declarada no codigo",
          "advance(): perceived_vol['bNIV'] = 0,25; "
          + _ROTULO_CONTROLE),
    # Alavancagem por personalidade no retorno da carteira.
    Param("alavancagem_especulador", 1.8, "multiplo do retorno",
          "advance(): leverage['especulador'] = 1,8; "
          + _ROTULO_CONTROLE),
    Param("alavancagem_tomador", 1.4, "multiplo do retorno",
          "advance(): leverage['tomador'] = 1,4; "
          + _ROTULO_CONTROLE),
    Param("alavancagem_maximalista", 1.2, "multiplo do retorno",
          "advance(): leverage['maximalista'] = 1,2; "
          + _ROTULO_CONTROLE),
    Param("alavancagem_padrao", 1.0, "multiplo do retorno",
          "advance(): leverage.get(kind, 1,0) para as demais "
          "personalidades; " + _ROTULO_CONTROLE),
    # Utilidade de alocacao dos clientes (advance()).
    Param("util_coef_retorno_esperado", 4, "coef. sobre yh*exp_ret",
          "advance(): u = yh*exp_ret[a]*4 - ...; "
          + _ROTULO_CONTROLE),
    Param("util_coef_variancia_percebida", 2,
          "coef. sobre ra*perceived_vol^2",
          "advance(): u = ... - ra*perceived_vol[a]**2*2 + ...; "
          + _ROTULO_CONTROLE),
    Param("util_centro_vol_percebida", 0.5, "centro de sp*(centro-vol)",
          "advance(): u = ... + sp*(0,5 - perceived_vol[a]) - ...; "
          + _ROTULO_CONTROLE),
    Param("util_penalidade_iliquidez_sniv_bniv", 0.3,
          "coef. sobre lq (so sNIV/bNIV)",
          "advance(): u = ... - lq*(0,3 se a em sNIV/bNIV, senao 0); "
          + _ROTULO_CONTROLE),
    Param("util_ruido_gaussiano_sigma", 0.05, "desvio do ruido (media 0)",
          "advance(): u = ... + rng.gauss(0, 0,05); "
          + _ROTULO_CONTROLE),
    Param("util_coef_premium_niv", 6, "coef. sobre premium (so NIV)",
          "advance(): se a == 'NIV', u -= premium*6; "
          + _ROTULO_CONTROLE),
    Param("util_penalidade_bniv_sem_desconto", 1.0,
          "penalidade fixa de utilidade (so bNIV)",
          "advance(): se a == 'bNIV' e premium > -0,01, u -= 1,0; "
          + _ROTULO_CONTROLE),
    Param("util_limiar_premium_bniv", -0.01, "fracao de premium",
          "advance(): penalidade do bNIV vale quando premium > "
          "-0,01; " + _ROTULO_CONTROLE),
    Param("util_coef_softmax", 2.2, "coef. sobre (u - max(u))",
          "advance(): peso alvo proporcional a exp((u-max)*2,2); "
          + _ROTULO_CONTROLE),
    Param("velocidade_rebalanceamento_arbitrador", 0.5,
          "fracao do caminho ao alvo/rodada",
          "advance(): speed = 0,5 se kind == 'arbitrador'; "
          + _ROTULO_CONTROLE),
    Param("velocidade_rebalanceamento_padrao", 0.15,
          "fracao do caminho ao alvo/rodada",
          "advance(): speed = 0,15 para as demais personalidades; "
          + _ROTULO_CONTROLE),
    Param("limiar_falencia_fracao_inicial", 0.15,
          "fracao do caixa inicial",
          "advance(): falencia quando wealth < 0,15*initial; "
          + _ROTULO_CONTROLE),
    # Margin stop do nanocosmo (correcao 2026-12-17, forward emulado
    # reprovado em A1/A4): o gatilho e o bonus REUSAM cr_liquidacao
    # (1,5) e bonus_liquidacao (0,10 da divida de margem) da fatia
    # 12, sem numero novo; o unico numero novo e a reentrada.
    Param("margin_stop_reentrada_fracao_inicial", 1.0,
          "fracao do caixa inicial",
          "correcao 2026-12-17 (margin stop apos A1/A4 do forward "
          "emulado): cliente liquidado fica desalavancado em NIV "
          "ate wealth >= 1,0*initial (margem inicial restaurada); "
          "so entao pode realavancar. Regra declarada do desenho, "
          "nao medida de mercado"),
    # Dinamica do premium (estado interno do forward, nao preco de
    # mercado observado — ver PARAMETROS_AUSENTES_V1).
    Param("premium_teto_absoluto", 0.08, "fracao (clamp +-)",
          "advance(): premium = max(-0,08, min(0,08, ...)); "
          + _ROTULO_CONTROLE),
    Param("premium_ganho_fluxo", 0.6, "coef. sobre flow/total",
          "advance(): premium += 0,6*flow/max(total, 1e-9); "
          + _ROTULO_CONTROLE),
    Param("premium_decaimento_rodada", 0.05, "fracao do premium/rodada",
          "advance(): premium -= 0,05*premium; " + _ROTULO_CONTROLE),
    # Populacao e sementes do nanocosmo forward.
    Param("nanocosmo_clientes", 300, "clientes",
          "init(): make_clients(300, seed=7); " + _ROTULO_CONTROLE),
    Param("nanocosmo_seed_clientes", 7, "semente (seed)",
          "init(): make_clients(300, seed=7); " + _ROTULO_CONTROLE),
    Param("nanocosmo_seed_ruido_offset", 99, "offset da semente/rodada",
          "advance(): rng = random.Random(rounds + 99); "
          + _ROTULO_CONTROLE),
)

# Tabela Bitiodica v1 congelada (fatia 02): mesmos numeros da SPEC-v1.md.
# (elemento, funcao, massa_CR, carga, spin, meia_vida_dias, beta, quem_paga)
ELEMENTOS_V1 = (
    ("BTC", "lastro/vacuo", None, 0, "imediato", None, 1.00, "ninguem (exogeno)"),
    ("NIV (Nv)", "unidade de conta/reserva senior", 1.5, +1, "resgate ~1d",
     None, 0.10, "cunhador (equity) + spread/demurrage"),
    ("VOL", "absorver choque morrendo primeiro", 0.25, -1, "~30d", None,
     2.20, "detentor da VOL (perde primeiro)"),
    ("sNIV", "poupanca travada com rendimento", 1.5, +1, "~30d", 30,
     0.10, "taxa do tomador (spread)"),
    ("bNIV", "titulo de contracao", 1.5, 0, "~90d", 90,
     0.05, "detentor (trava capital)"),
    ("NIV-g", "pagamento, isotopo spin alto", 1.5, +1,
     "transferencia instantanea; resgate capado", None, 0.10,
     "LSP capital proprio contra BTC; hub nao-custodial"),
    ("Kc", "compromisso pre-crash/termometro", None, 0, "30d qtd flutuante",
     30, None, "orcamento fixo 0,208% de Q/ano"),
)
# Buracos de funcao = limites declarados da v1 (SPEC-v1.md), nao bloqueios.
# Changelog 2026-12-17 (integrador, fatia 20): "crise sem comprador de
# VOL integrada a familia (fatia 11)" saiu da lista — fatia fechada na
# rodada 05:52 (crise_integrada.py + regra de haircut na SPEC v1.1);
# o limite que resta e tamanho/fonte da reserva, declarado na SPEC.
BURACOS_V1 = ("beta negativo (INV fora: venue externa)",
              "pagador do bootstrap abaixo de Q=38xP",
              "deriva: denominacao longa so rolante CRTP (fatia 08 "
              "fechada 2026-12-17); D/aprendizado/demanda reais "
              "pos-v1.0, sem promessa de estabilidade de decada",
              "adocao real como unidade de conta (pos-v1.0)")

# Parametros SEM numero adotado (A4, registrado 2026-12-17): limite
# declarado, nao numero inventado. Ficam fora de PARAMS de proposito:
# get() levanta KeyError para eles. Valor de cenario em arquivo de
# laboratorio nao e valor adotado ate ser promovido com data, origem
# e changelog neste arquivo e na SPEC-v1.md.
# (nome, o que falta, estado)
PARAMETROS_AUSENTES_V1 = (
    ("psi_teto_resgate_niv_g",
     "teto psi do resgate capado do NIV-g (% de Q/dia) e o desconto "
     "de fila que dele decorre",
     "SEM NUMERO: a SPEC-v1.md usa psi sem valor; cenarios de "
     "laboratorio (spin_alto_pagamento.py, psi 1%/5% ao dia) nao sao "
     "valor adotado. 'Desconto pequeno e honesto' e hipotese ate "
     "psi + simulacao de fila."),
    ("fonte_premium_niv",
     "onde o premium da NIV e medido fora do nanocosmo (mercado "
     "secundario inexistente no bootstrap) e o gatilho de contracao "
     "via bNIV que dele depende",
     "SEM FONTE declarada: no forward o premium e estado interno "
     "atualizado por fluxo (coeficientes acima), nao preco de "
     "mercado observado."),
    ("ponto_focal_ema",
     "janela e ganho do ponto focal/EMA citado no desenho",
     "SEM NUMERO: nenhum dos dois esta congelado neste arquivo nem "
     "na SPEC-v1.md (A4)."),
)

_BY_NAME = {p.nome: p for p in PARAMS}


def get(nome):
    """Valor numerico do parametro congelado (KeyError se nao existe)."""
    return _BY_NAME[nome].valor


def main():
    print("BitChem/NIV — parametros vigentes v1 (congelado 2026-12-17)")
    print("Projeto de pesquisa. Fiat so termometro. Nenhum preco inventado.")
    print()
    for p in PARAMS:
        print(f"{p.nome:38s} {p.valor:>10g}  {p.unidade}")
        print(f"{'':38s} origem: {p.origem}")
    # Conferencias derivadas (nao sao parametros novos):
    p_pool = get("pool_cortavel_p")
    q = get("escala_minima_q_sobre_p") * p_pool
    print()
    print(f"Derivado: Q = 38 x P = 38 x {p_pool:g} = {q:g} unidades "
          f"(Q_ref herdado 2142, diferenca de arredondamento).")
    print(f"Derivado: residuo rota barata a Q=38xP = spread "
          f"{get('spread_retido'):g} - total "
          f"{get('ledger_total_q38_rota_barata'):g} = "
          f"{get('spread_retido') - get('ledger_total_q38_rota_barata'):.3f}"
          f"% de Q/ano.")
    assert abs(get("taxa_tomador_herdada")
               - get("taxa_sniv_mercado_cheio_herdada") - 1.19) < 1e-9
    print("Conferencia: retido herdado 4,47 - 3,28 = 1,19 pp. OK")
    print()
    print("Tabela Bitiodica v1 congelada (mesmos numeros da SPEC-v1.md):")
    for nome, funcao, massa, carga, spin, mv, beta, paga in ELEMENTOS_V1:
        print(f"{nome:10s} massa={massa} carga={carga:+d} spin={spin} "
              f"meia-vida={mv} beta={beta} | {funcao} | paga: {paga}")
    print("Buracos (limites da v1):")
    for b in BURACOS_V1:
        print(f"  - {b}")
    print("Parametros ausentes (sem numero adotado, limite declarado):")
    for nome, falta, estado in PARAMETROS_AUSENTES_V1:
        print(f"  - {nome}: falta {falta}")
        print(f"    {estado}")


if __name__ == "__main__":
    main()
