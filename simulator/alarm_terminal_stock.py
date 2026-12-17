"""BitChem rodada 2026-12-16 16:43 -03: formacao do estoque terminal K_c.

Pergunta nomeada as 16:13: quem forma o estoque terminal de 105-140
(4,9-6,5% de Q=2142), a que taxa de compromisso, contra as reguas
reais (funding ~7%/ano, protocolo de lending de referência BTC ~0,31%/ano), com que concentracao
e correlacao com captura (21 operadores / detentores de VOL)?

Achado central de denominacao: o lote liquidado paga divida*R sats e
entrega colateral = 1,10*divida*R sats (CR_sat de liquidacao 1,1).
Quem compromete BTC (po seco em sats) recebe +10% em sats por lote
exercido, qualquer que seja a queda extra x em fiat: x so morde quem
mede em fiat (po seco em stablecoin, que poderia comprar mais BTC
depois da queda) ou quem compara com timing perfeito. Logo a curva
de oferta segmenta por moeda do po seco, nao so por apetite a risco.

Ancoras declaradas (nao evidencia forward): Q=2142, K_c=105-140,
deficit D=12,5/dia, excesso 10%, distribuicoes de x das 15:43/16:13.
Cenarios hipoteticos declarados, marco zero respeitado.
"""
import json
from pathlib import Path

Q, KC_LO, KC_HI, EXCESS = 2142.0, 105.0, 140.0, 1.10
DISTS = {
    "declarada_1543": {0.0: .50, 0.1: .30, 0.2: .15, 0.4: .05},
    "gorda":          {0.0: .40, 0.1: .25, 0.2: .20, 0.4: .10, 0.6: .05},
    "muito_gorda":    {0.0: .30, 0.2: .30, 0.4: .25, 0.6: .15},
}
out = {"anchors": {"Q": Q, "K_c_range": [KC_LO, KC_HI],
                   "K_c_pct_Q": [round(KC_LO / Q * 100, 1),
                                 round(KC_HI / Q * 100, 1)]}}

# 1) Po seco em fiat: compromisso = put curta. Perda por evento vs
#    ordem limite gratuita e cancelavel, por unidade exercida:
#    L(x) = max(0, 1 - 1,10*(1-x))  (pagou 1, colateral vale isso em
#    fiat apos queda extra x; bonus b=0 aqui, b substitui taxa).
#    Taxa justa c* = lambda * E[L] + premio de trava. lambda = eventos
#    de exercicio por ano (declarado).
out["fiat_powder"] = {}
for name, dist in DISTS.items():
    el = sum(p * max(0.0, 1 - EXCESS * (1 - x)) for x, p in dist.items())
    out["fiat_powder"][name] = {
        "E_loss_per_event_pct": round(el * 100, 2),
        "fair_fee_pct_yr": {f"lambda={lam}": round(lam * el * 100, 2)
                            for lam in (0.5, 1.0, 2.0)},
        # delta sobre Q se K_c=120 for todo fiat, lambda=1
        "delta_pct_yr_Kc120_lambda1": round(el * 120 / Q * 100, 3)}

# 2) Po seco em BTC (sats): ganho por lote exercido = excesso, em sats,
#    independente de x. Taxa justa = custo de oportunidade real +
#    trava + risco de sistema (p_falha*LGD declarado), MENOS ganho
#    esperado do excesso (lambda * utilizacao * 10%): se o excesso
#    esperado ja paga, a taxa de compromisso de equilibrio pode ser
#    zero ou negativa (leilao de compromisso: vendedor paga p/ entrar).
#    Reguas: protocolo de lending de referência BTC 0,31%/ano (emprestimo retiravel); funding
#    cash-and-carry ~7%/ano NAO e regua do terminal (exige short em
#    perp + margem em corretora; quem faz isso e arbitrador, nao
#    comprador terminal, e devolve o problema do tau).
out["btc_powder"] = {}
for lam in (0.5, 1.0, 2.0):
    for util in (0.5, 1.0):
        gain = lam * util * (EXCESS - 1)
        for lock_sys in (0.01, 0.02, 0.033):  # trava+sistema declarado
            c_star = 0.0031 + lock_sys - gain
            out["btc_powder"][f"lambda={lam},util={util},"
                              f"lock+sys={lock_sys:.3f}"] = {
                "expected_excess_gain_pct_yr": round(gain * 100, 2),
                "fair_fee_pct_yr": round(c_star * 100, 2)}
# delta se taxa travada em 0 (piso) vs 2%/ano, K_c=105-140
out["delta_pct_yr"] = {
    f"fee={fee:.0%},Kc={kc:.0f}": round(fee * kc / Q * 100, 3)
    for fee in (0.0, 0.02, 0.05, 0.089) for kc in (KC_LO, 120.0, KC_HI)}

# 3) Concentracao: K_c=120 dividido por N vendedores iguais; HHI e
#    N efetivo. Se os vendedores forem os 21 operadores, cada um trava
#    5,7 (2,7x o stake S'=5,59 da opcao (a) em unidades comparaveis) e
#    a falha de renovacao de 11 = maioria do K_c some no proximo evento.
out["concentration_Kc120"] = {}
for n in (7, 11, 21, 50, 100, 300):
    out["concentration_Kc120"][f"N={n}"] = {
        "per_seller": round(120 / n, 2), "HHI": round(1 / n, 4),
        "loss_if_top11_exit_pct": round(min(11, n) / n * 100, 1)}
# Mas: K_c pre-financiado em escrow com exercicio automatico nao tem
# discricionariedade no evento: concentracao morde na RENOVACAO e na
# governanca, nao na execucao. Identidade/stake da opcao (a) e
# desnecessaria p/ vendedor de K_c travado; exigi-la encolhe a oferta.

# 4) Renovacao: exercido, vendedor recebe 1,10x em sats; se re-comprometer
#    o recebido, o estoque regenera +10% por evento cheio. Fuga pos-evento
#    (fracao phi do estoque nao renova) e o unico vazamento:
out["renewal_Kc120"] = {}
for phi in (0.0, 0.25, 0.5, 0.75):
    stock = 120.0
    path = []
    for _ in range(4):
        stock = stock * (1 - phi) * EXCESS if phi < 1 else 0
        path.append(round(stock, 1))
    out["renewal_Kc120"][f"phi_exit={phi}"] = path
# phi de equilibrio (estoque constante): (1-phi)*1,10=1 -> phi=9,1%.
out["phi_breakeven"] = round(1 - 1 / EXCESS, 4)

# 5) Correlacao com captura/VOL: fracao omega do K_c e o mesmo capital
#    que detem VOL/opera; no crash esse capital sofre margin call fora
#    e nao renova com prob. q. K_c efetivo no 2o evento:
out["overlap_second_event_Kc120"] = {}
for omega in (0.0, 0.5, 1.0):
    for q in (0.25, 0.5, 1.0):
        eff = 120 * (1 - omega * q) * EXCESS
        out["overlap_second_event_Kc120"][f"omega={omega},q={q}"] = \
            round(eff, 1)
# K_c travado em sats nao marca a mercado em sats: a correlacao e de
# liquidez externa do dono, nao do colateral. Separar dono (teto por
# vendedor, ex. <=2% de Q = 42,8 -> N>=3 p/ 120; <=0,5% de Q -> N>=12)
# e barato se a oferta em sats for profunda; caro se nao for.
out["seller_cap"] = {f"cap={cap:.1%}Q": int(-(-120 // (cap * Q)))
                     for cap in (0.02, 0.01, 0.005, 0.002)}

if __name__ == "__main__":
    dest = (Path(__file__).resolve().parents[1] / "state" /
            "simulator_state" / "alarm_terminal_stock_2026-12-16.json")
    dest.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(json.dumps(out, indent=2, ensure_ascii=False))
