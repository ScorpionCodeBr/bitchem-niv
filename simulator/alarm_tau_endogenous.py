"""BitChem rodada 2026-12-16 16:13 -03: tau endogeno do K_c.

Pergunta nomeada as 15:43: a revenda do lote comprado depende de quem
compra BTC/NIV no crash (o comprador do comprador). Se a absorcao de
revenda A2 for menor que o deficit D que o K_c cobre, tau cresce sem
limite (Lei de Little) e K_c maior so adia o esgotamento. Distingue
comprador intermediario (fluxo, precisa reciclar) de comprador terminal
(estoque, quer o BTC e nao revende: tau infinito por escolha, e isso
nao e falha). Liquidação do leilao em sNIV/bNIV troca tau por desconto.
Cauda de x mais gorda que a declarada as 15:43 recalcula b*.

Ancoras das rodadas anteriores (declaradas, nao evidencia forward):
Q=2142, geracao a v=3%/dia = 17,5/dia, A_crash=5,0/dia, deficit
D=12,5/dia sobre A_crash, K_c=87,7 (tau=7d), excesso padrao 10%.
Cenarios hipoteticos declarados, marco zero respeitado.
"""
import json
from pathlib import Path

Q, GEN, A_CRASH = 2142.0, 17.5, 5.0
D = GEN - A_CRASH            # 12,5/dia que o K_c precisa absorver
KC = 87.7
EXCESS = 1.10                # colateral/de divida no lote

out = {"anchors": {"Q": Q, "generation_per_day": GEN, "A_crash": A_CRASH,
                   "deficit_D_per_day": D, "K_c": KC}}

# 1) Intermediario puro: vazao sustentavel = A2, nao K_c/tau com tau fixo.
#    Se A2 < D, inventario cresce (D-A2)/dia, tau(t)=inventario/A2 -> inf,
#    e o K_c esgota em K_c/(D-A2) dias. K_c necessario p/ evento de T dias:
#    K = (D-A2)*T (reciclagem durante o evento conta).
rows = {}
for a2 in (0.0, 2.5, 5.0, 10.0, 12.5, 17.5):
    rows[f"A2={a2}"] = {
        "sustainable": a2 >= D,
        "days_until_Kc_exhausted": None if a2 >= D else round(KC / (D - a2), 1),
        "K_needed_T7": round(max(D - a2, 0) * 7, 1),
        "K_needed_T14": round(max(D - a2, 0) * 14, 1),
        "K_needed_T30": round(max(D - a2, 0) * 30, 1),
        "tau_at_full_inventory_days": None if a2 == 0 else round(KC / a2, 1),
    }
out["intermediary_only"] = rows

# 2) Mistura: fracao theta do K_c e comprador terminal (estoque, nao
#    recicla nem precisa), (1-theta) e intermediario com revenda A2.
#    Absorcao total num evento de T dias = theta*K_c (uma vez)
#    + min((1-theta)*K_c + A2*T, ...) na pratica: fluxo sustentavel
#    apos o estoque terminal encher = A2; o estoque total disponivel
#    antes de a fila voltar = K_c + A2*T. Theta nao muda o total,
#    muda QUEM paga e a credibilidade: terminal nao foge por tau,
#    foge so se o desconto b nao pagar a cauda x.
out["total_absorbable_Kc_plus_A2T"] = {
    f"A2={a2},T={t}": round(KC + a2 * t, 1)
    for a2 in (2.5, 5.0, 10.0) for t in (7, 14, 30)}
out["deficit_total"] = {f"T={t}": D * t for t in (7, 14, 30)}

# 3) A2 correlacionado com a cauda x: comprador do comprador some
#    quando a faca cai. A2(x)=A20*(1-x)^gamma, A20=10 declarado.
for gamma in (1.0, 2.0):
    out[f"A2_of_x_gamma{gamma}"] = {
        f"x={x}": round(10.0 * (1 - x) ** gamma, 2)
        for x in (0.0, 0.1, 0.2, 0.4, 0.6)}

# 4) Liquidacao em bNIV/sNIV: sistema paga o lote com claim futuro em
#    vez de exigir revenda de BTC agora. bNIV paga 1 NIV na recuperacao
#    com prob. p (declarada) e vale (1-h) em estresse; desconto implicito
#    que o comprador exige = bonus b equivalente. Se bNIV negocia a
#    desconto d, pagar em bNIV custa ao sistema 1/(1-d) de face futura
#    por unidade presente: tau vira maturidade, preco vira diluicao.
out["pay_in_bniv_face_per_unit"] = {
    f"discount={d}": round(1 / (1 - d), 3) for d in (0.05, 0.1, 0.2, 0.4)}

# 5) Cauda de x mais gorda: b* = 1 - EXCESS/E[1/(1-x)] (formula 15:43).
def b_star(dist):
    e = sum(p / (1 - x) for x, p in dist.items())
    return e, 1 - EXCESS / e

dists = {
    "declarada_1543": {0.0: .50, 0.1: .30, 0.2: .15, 0.4: .05},
    "gorda":          {0.0: .40, 0.1: .25, 0.2: .20, 0.4: .10, 0.6: .05},
    "muito_gorda":    {0.0: .30, 0.2: .30, 0.4: .25, 0.6: .15},
}
out["b_star_by_tail"] = {}
for name, dist in dists.items():
    e, b = b_star(dist)
    # perda esperada alem do teto b_max=10% (volta p/ fila/reserva),
    # por unidade de lote: E[max(0, (1-b_max) - EXCESS*(1-x))]... em
    # fracao do preco pago: falta = max(0, 1 - EXCESS*(1-x)/(1-b_max))
    short = sum(p * max(0.0, 1 - EXCESS * (1 - x) / 0.9)
                for x, p in dist.items())
    out["b_star_by_tail"][name] = {
        "E_1_over_1minusx": round(e, 3), "b_star_pct": round(b * 100, 2),
        "expected_shortfall_beyond_bmax10_pct_of_lot": round(short * 100, 2)}

# 6) Custo delta se K_c tiver de cobrir T=14 sem reciclagem util (A2=2,5):
for k in (87.7, 140.0, 175.0, 262.5):
    out.setdefault("delta_pct_per_year_at_5pct_fee", {})[f"K_c={k}"] = \
        round(0.05 * k / Q * 100, 3)

if __name__ == "__main__":
    dest = (Path(__file__).resolve().parents[1] / "state" /
            "simulator_state" / "alarm_tau_endogenous_2026-12-16.json")
    dest.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(json.dumps(out, indent=2, ensure_ascii=False))
