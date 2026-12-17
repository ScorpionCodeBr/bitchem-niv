"""BitChem alarm layer, option (a): trigger statistic capture vs panic
(named next attack 2026-12-16 04:13, after exit/fork).

Inherited: mass-exit objective trigger forfeiting the 11 operators'
stake (61.49) deters planting only if false trigger probability
p_falso <= 1.82%/horizon (else honest cost at least doubles:
p*S' <= 0.102). Question: what observable statistic fires on capture
but not on an honest BTC crash?

Statistic proposed and priced here (declared scenarios, not forward
evidence; marco zero intact):
  d = (median - objective_BTC_reference) / objective_BTC_reference
  trigger = (d < -delta sustained m horizons) AND (exit fraction
             of liquid stock > phi in the same window)
Three structural points, each priced:
 1. SIGN. Extraction wants the median to UNDERSTATE BTC (liquidate /
    redeem cheap against users): d<0. Honest staleness in a crash
    leaves the median ABOVE spot: d>0. A one-sided trigger is, to
    first order, immune to crash lag; its false side is rally lag,
    where mass exit is not the panic direction. The AND with exit
    fraction makes the two false modes (crash: exits without d<0;
    rally: d<0 without exits) fail different conjuncts.
 2. LEVEL vs FLOW. A deviation delta is a level, not a per-horizon
    flow: persistent d=-delta extracts delta * turnover * Q per
    horizon, not delta*Q. Slow-bleed just under delta is bounded by
    turnover, which is what makes a loose delta survivable.
 3. DURATION vs CORRELATION. Requiring m consecutive horizons cuts
    p_falso as p^m only if honest deviations are independent across
    horizons; staleness in a trending crash/rally is correlated, so
    the honest price of duration is between p and p^m -- duration
    buys less than the independent arithmetic promises, and costs
    m horizons of extraction window (04:13: +4.51/horizon net).

Real anchor fetched this round (2026-12-16): reference-oracle BTC/USD and
ETH/USD feeds on the reference smart-contract chain's mainnet run a 0.5% deviation threshold
with a 1h heartbeat -- i.e. production honest oracles are DESIGNED
to sit up to 0.5% away from spot between updates. Any delta below
~0.5% therefore fires on designed honest behaviour unless the NIV
median updates much faster than a production feed (cost not priced
here; sigma_d scenarios span it).

Q scenarios as before: P=56.37 slash pool, Q=38P minimum scale.
Turnover tau and sigma_d are declared scenarios, not measurements:
no NIV market exists, so neither is observable yet.
"""
import json, math
from pathlib import Path
from statistics import NormalDist

N = NormalDist()
S_DED, COST_OP, GAIN, P = 5.59, 0.102, 5.63, 56.37
P_FALSE_MAX = COST_OP / S_DED          # 0.01825, do not double cost
Q38 = 38 * P
LIQUID = 1 - 0.346                     # trapped sNIV+bNIV, round 141


def main():
    out = {}
    print(f"p_falso maximo={100*P_FALSE_MAX:.2f}%/horizonte; "
          f"Q=38P={Q38:.0f}; fracao liquida={100*LIQUID:.1f}%\n")

    print("1) delta unilateral p/ p_falso=1,82% num horizonte, por "
          "sigma_d honesto (cenario declarado):")
    out["delta_one_horizon"] = {}
    for sigma in (0.001, 0.0025, 0.005, 0.01):
        z = N.inv_cdf(1 - P_FALSE_MAX)
        delta = z * sigma
        out["delta_one_horizon"][f"sigma={sigma}"] = {
            "z": round(z, 3), "delta": round(delta, 5)}
        print(f" sigma_d={100*sigma:.2f}%: z={z:.2f}, "
              f"delta={100*delta:.3f}%")
    print(" ancora real: reference-oracle feed BTC/USD tolera 0,5% de desvio "
          "por desenho (limiar de desvio, heartbeat 1h) -- delta "
          "abaixo disso dispara em comportamento honesto projetado, "
          "salvo mediana muito mais rapida que feed de producao.")

    print("\n2) sangria lenta sob o delta (nivel x giro): extracao/"
          "horizonte = delta*tau*Q, Q=38P; teto de conluio=5,63:")
    out["slow_bleed_Q38P"] = {}
    for delta in (0.0025, 0.005, 0.0105):
        row = {}
        for tau in (0.02, 0.10, 0.50, 1.0):
            flow = delta * tau * Q38
            row[f"tau={tau}"] = round(flow, 2)
        out["slow_bleed_Q38P"][f"delta={delta}"] = row
        print(f" delta={100*delta:.2f}%: " +
              ", ".join(f"tau={t}: {v:.2f}" for t, v in row.items()))
    tau_star = GAIN / (0.005 * Q38)
    out["tau_star_delta_0.5pct"] = round(tau_star, 3)
    print(f" a delta=0,5%, a sangria so alcanca o teto 5,63 se o giro "
          f"tau>={100*tau_star:.0f}% do estoque/horizonte; abaixo "
          f"disso o gatilho nem precisa disparar p/ teto ser menor "
          f"que o ganho ja precificado.")

    print("\n3) duracao m horizontes consecutivos (sigma_d=0,25%):")
    out["duration"] = {}
    for m in (1, 2, 3, 5):
        p_each = P_FALSE_MAX ** (1 / m)
        delta = N.inv_cdf(1 - p_each) * 0.0025
        window_profit = 4.51 * m
        out["duration"][f"m={m}"] = {
            "p_each_indep": round(p_each, 4),
            "delta": round(delta, 5),
            "window_profit_if_captured": round(window_profit, 2)}
        print(f" m={m}: p/horizonte (indep.)={100*p_each:.1f}%, "
              f"delta={100*delta:.3f}%, mas janela de extracao "
              f"antes do disparo paga {window_profit:.2f} ao cartel")
    print(" ressalva: desvio honesto por atraso e correlacionado em "
          "tendencia (crash/rally dura varios horizontes), logo "
          "p_falso real fica entre p e p^m -- duracao compra menos "
          "que a aritmetica independente, e o sinal (item 1) e quem "
          "separa crash de captura, nao a duracao.")

    print("\n4) conjuncao com saida: phi sobre o liquido "
          f"({100*LIQUID:.1f}% do estoque pode sair):")
    out["exit_conjunct"] = {}
    for phi in (0.10, 0.20, 0.33, 0.50):
        frac_q = phi * LIQUID
        out["exit_conjunct"][f"phi_liquid={phi}"] = {
            "frac_of_Q": round(frac_q, 4),
            "value_Q38P": round(frac_q * Q38, 1)}
        print(f" phi={100*phi:.0f}% do liquido = {100*frac_q:.1f}% "
              f"de Q ({frac_q*Q38:.0f} a Q=38P) saindo na janela")
    print(" panico honesto: saida alta, d>0 (mediana atrasada acima "
          "do spot) -> conjuncao nao dispara. Rally honesto: d<0 "
          "possivel, saida em massa nao e a direcao do panico. "
          "Captura: d<0 persistente E saida citando o desvio. "
          "Quem quebra a conjuncao e o cartel paciente: extrai sob "
          "delta sem provocar saida -- teto disso e o item 2.")

    print("\n5) o preco do 'objetivo': a referencia contra a qual d "
          "e medido nao pode ser a propria mediana nem uma fonte "
          "unica capturavel; se for TWAP de exchanges assinado, a "
          "captura migra p/ a referencia (custo de manipular TWAP "
          "de BTC e alto, mas nao precificado aqui) e se a "
          "referencia for boa o bastante p/ gatilho, a pergunta "
          "volta: por que a mediana de 21 existe p/ preco, e nao "
          "so p/ o que a referencia nao ve (estado interno)?")
    out["objective_reference"] = (
        "trigger reference must be independent of the median; a "
        "good-enough objective BTC reference reopens why 21 "
        "operators report price at all vs only internal state")

    print("\nveredito: gatilho unilateral (d<-delta) + saida em "
          "massa separa captura de panico pelo SINAL e pela "
          "conjuncao, nao por volume nem duracao; delta~0,5% (o "
          "que feed honesto de producao tolera) com giro tau<53%/"
          "horizonte mantem a sangria sob o delta abaixo do teto "
          "de conluio ja precificado, a Q=38P. Buracos honestos: "
          "sigma_d e tau nao sao observaveis sem mercado NIV; "
          "referencia objetiva independente nao precificada; "
          "cartel que extrai na direcao oposta (d>0, inflar BTC) "
          "precisa do gatilho espelho, cujo falso e exatamente o "
          "crash honesto -- assimetria a precificar.")
    out["verdict"] = ("one-sided deviation + mass-exit conjunction "
                      "separates capture from panic by sign; "
                      "delta~0.5% with turnover<53%/horizon caps "
                      "slow bleed below collusion ceiling at Q=38P; "
                      "mirror trigger (d>0) false mode is the "
                      "honest crash itself")
    path = (Path(__file__).resolve().parents[1] / "state" /
            "simulator_state" / "alarm_trigger_statistic_2026-12-16.json")
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"\nsalvo: {path.name}")


if __name__ == "__main__":
    main()
