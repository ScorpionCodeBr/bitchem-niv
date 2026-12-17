"""BitChem rodada 2026-12-16 17:13 -03: premio de risco de sistema do
vendedor de K_c e desenho de leilao que nao selecione capturador.

Pergunta nomeada as 16:43: o po seco em BTC ganha +10% em sats por lote
exercido, mas so se o sistema entregar o colateral no crash. Quanto vale
p_falha x LGD sob captura (11-de-21) e sob falha de entrega, o que o
escrow automatico prova e o que nao prova, e que leilao de compromisso
(taxa, teto, prazo, janela de renovacao) nao seleciona capturador?

Ideia central testada: LGD nao e dado da natureza, e escolha de desenho.
Se o principal do vendedor volta por timelock independente dos
operadores (escrow so pode gastar em exercicio contra lote, ou devolver
no vencimento), captura/falha morde no maximo o excesso+taxa, nao o
principal: LGD cai de ~100% para ~10% e o premio de sistema colapsa.
Sem timelock (principal sob multisig dos operadores), LGD ~50-100% e
a taxa volta a ser preco de verdade.

Ancoras declaradas (nao evidencia forward): Q=2142, K_c=120, excesso
10%, protocolo de lending de referência BTC 0,31%/ano, trava declarada 1,0%/ano, lambda eventos/ano,
utilizacao u do estoque por evento. Cenarios hipoteticos declarados,
marco zero respeitado.
"""
import json
from pathlib import Path

Q, KC, EXCESS = 2142.0, 120.0, 0.10
OPP, LOCK = 0.0031, 0.010          # protocolo de lending de referência BTC real; trava declarada
out = {"anchors": {"Q": Q, "K_c": KC, "excess_pct": 10.0,
                   "opp_lending_pct_yr": 0.31, "lock_pct_yr_declared": 1.0}}

# 1) Premio de sistema = p_falha(ano) x LGD. Tres desenhos de escrow:
#    A) principal sob multisig 11-de-21 dos operadores: captura pode
#       reter principal -> LGD 50-100%.
#    B) timelock de devolucao + exercicio automatico contra lote:
#       captura so desvia excesso/taxa ou atrasa -> LGD ~10% (o excesso
#       esperado) + custo de atraso declarado 2% -> 12%.
#    C) B + prova de colateral do cofre antes do exercicio (vendedor so
#       paga contra entrega atomica do lote): falha de entrega vira
#       nao-exercicio, LGD ~ atraso 2%.
#    Taxa justa do vendedor em sats: c* = opp + trava + p*LGD
#       - lambda*u*excesso (ganho esperado do excesso).
DESIGNS = {"A_multisig_operadores_LGD50": 0.50,
           "A_multisig_operadores_LGD100": 1.00,
           "B_timelock_LGD12": 0.12,
           "C_timelock_atomico_LGD2": 0.02}
out["system_premium"] = {}
for name, lgd in DESIGNS.items():
    row = {}
    for p in (0.01, 0.02, 0.05, 0.10, 0.20):
        prem = p * lgd
        # c* no cenario central lambda=1, u=0,5 -> excesso esperado 5%/ano
        c_star = OPP + LOCK + prem - 1.0 * 0.5 * EXCESS
        row[f"p={p:.0%}"] = {"premium_pct_yr": round(prem * 100, 2),
                             "fair_fee_pct_yr_lam1_u05": round(c_star * 100, 2),
                             "delta_pct_yr_on_Q": round(max(c_star, 0) * KC / Q * 100, 3)}
    out["system_premium"][name] = row

# p de equilibrio em que c* = 0 (acima disso a taxa vira preco de verdade)
out["breakeven_p_fail"] = {}
for name, lgd in DESIGNS.items():
    for lam, u in ((0.5, 0.5), (1.0, 0.5), (1.0, 1.0), (2.0, 0.5)):
        headroom = lam * u * EXCESS - OPP - LOCK   # folga p/ premio
        out["breakeven_p_fail"][f"{name}|lam={lam},u={u}"] = (
            round(headroom / lgd * 100, 1) if headroom > 0 else None)

# 2) Correlacao p_falha com o crash: o premio relevante nao e p medio,
#    e p dado exercicio (falha justamente quando o lote e exercido).
#    Se p_ano=5% concentrado nos eventos (lambda=1), p|exercicio pode
#    ser 5% (independente) a 50% (falha so no crash, declarado).
#    Perda esperada por ano = lambda * p|exercicio * LGD * u_exposto.
#    Com timelock LGD=12% mesmo p|ex=50% custa 6%*u; sem, 50%*u.
out["correlated_failure"] = {}
for name, lgd in DESIGNS.items():
    out["correlated_failure"][name] = {
        f"p_dado_exercicio={pe:.0%}": round(pe * lgd * 100, 2)
        for pe in (0.05, 0.20, 0.50)}   # %/ano a lambda=1, u=1

# 3) Selecao adversa do leilao: capturador valoriza a posicao alem da
#    taxa (opcao de reter/renegociar na renovacao). Teto do valor de
#    captura por unidade/ano = custo da alternativa do sistema
#    (po seco em fiat ~8,85%/ano sob cauda gorda, rodada 16:43): acima
#    disso o sistema troca de fornecedor. Honesto a taxa 0 tem folga
#    = excesso esperado - opp - trava - premio. Se V_captura > folga
#    honesta, leilao por menor taxa (aceitando lance negativo) seleciona
#    capturador: ele subsidia ate V_captura.
FIAT_ALT = 0.0885
honest_headroom = 1.0 * 0.5 * EXCESS - OPP - LOCK - 0.05 * 0.12  # B, p=5%
out["auction_selection"] = {
    "capture_value_cap_pct_yr": round(FIAT_ALT * 100, 2),
    "honest_headroom_pct_yr_B_p5": round(honest_headroom * 100, 2),
    "negative_bids_select_capturer": FIAT_ALT > honest_headroom,
    # piso de taxa zero + rateio pro-rata entre lances no piso: capturador
    # nao compra participacao com subsidio; para ter s% do K_c precisa
    # postar s% do capital, igual ao honesto.
    "floor_zero_prorata": "subsidio nao compra participacao; "
                          "participacao = capital postado / total postado",
}

# 4) Teto por vendedor sem identidade e ficcao (sybil divide em N
#    escrows). O que limita captura de renovacao sem identidade:
#    (a) exercicio automatico: durante o evento nao ha discricionariedade;
#    (b) vencimentos escalonados em T tranches: numa janela de evento,
#        so 1/T do estoque esta em renovacao; mesmo capturando 100% da
#        tranche que vence, a perda por janela e K_c/T, e repor leva T
#        janelas de leilao continuo;
#    (c) prazo de trava longo reduz frequencia de renovacao mas cobra
#        trava maior do honesto (declarado: +0,5%/ano por ano extra).
out["staggered_maturities"] = {}
for t in (1, 4, 12, 26, 52):
    out["staggered_maturities"][f"T={t}"] = {
        "max_loss_per_window_pct_Kc": round(100 / t, 1),
        "max_loss_units": round(KC / t, 1),
        "windows_to_replace_full_stock": t}
# perda acumulada se capturador vence toda renovacao por w janelas
out["capture_ramp_T12"] = {
    f"janelas={w}": round(min(w / 12, 1.0) * 100, 1) for w in (1, 3, 6, 12)}

# 5) Prazo de trava: custo honesto vs frequencia de renovacao.
#    Trava declarada 1,0%/ano (90d) + 0,5%/ano por ano adicional.
out["lock_term"] = {}
for days in (30, 90, 180, 365, 730):
    lock = LOCK + 0.005 * max(days / 365 - 0.25, 0)
    c_star = OPP + lock + 0.05 * 0.12 - 0.05     # B, p=5%, lam=1, u=0,5
    out["lock_term"][f"{days}d"] = {
        "lock_pct_yr_declared": round(lock * 100, 2),
        "fair_fee_pct_yr": round(c_star * 100, 2),
        "renewals_per_yr": round(365 / days, 1)}

dest = (Path(__file__).resolve().parents[1] / "state" /
        "simulator_state" / "alarm_system_risk_auction_2026-12-16.json")
dest.write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps(out, indent=1, ensure_ascii=False))
