"""Oferta de cunhagem sob estresse fiat + concentracao + cura indexada a R.

Hipotese declarada (2026-12-16 19:13 -03), nao evidencia forward.
Ancora da rodada anterior (18:43): Q=2142, p* do cunhador 0,23-2,42%
(CR>=1,5), fluxo de cunhagem e o gargalo, d justo da cura 0,5-2,6%.

Perguntas:
1) Quem cunha quando o BTC cai 30-50% em fiat? O contrato e em sats,
   mas o detentor mede riqueza em fiat e pode precisar vender.
   Custo do cunhador sob estresse = carrego (funding sobe) + opcao de
   venda perdida (travar CR*R sats por T dias impede vender essa fatia;
   se ele esperava vender com prob. q, o custo esperado e q*queda
   esperada evitada sobre a fatia travada liquida da divida) + risco R.
   A divida em NIV e hedge parcial: vender a NIV cunhada devolve R sats
   liquidos, entao a exposicao fiat liquida e (CR-1)*R + R = CR*R em
   sats contra divida de R sats -> exposicao liquida (CR-1)*R sats.
   Travar nao aumenta exposicao vs simplesmente segurar CR*R sats;
   aumenta ILÍQUIDEZ: dos CR*R, so R(1+p) esta liquido.
2) Teto de emissao por identidade/stake (opcao a) limita o fluxo justo
   quando ele e a defesa? Quantos cunhadores p/ Delta=10% de Q com
   teto x% de Q, e quanto o stake por cunhador adiciona a p*.
3) Cura com janela tau>1d indexada a R: claim senior face
   0,1(1+d)*(R_tau/R0) protege o curador; quem paga e o tomador;
   solvencia do claim vs colateral pos-cura 1,2 (unid. divida*R0).
"""
import json, math
from pathlib import Path

Q = 2142.0
OUT = Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "alarm_mint_stress_2026-12-16.json"
res = {}

# 1) p* sob estresse: componentes em % de R (preco de 1 NIV em sats)
# carrego: funding APR cenarios declarados; capital proprio (CR-1)*R.
# iliquidez: q = prob. de querer vender a fatia travada em T dias;
# queda adicional esperada condicional g; fatia iliquida = (CR-1)*R
# (R volta liquido na venda da NIV). Custo = q*g*(CR-1) em % de R,
# mas limitado: quem ja ia segurar (q=0, maximalista) nao paga nada.
# risco R: prob. R subir ate liquidar (CR->1,1) em T dias a v_eff;
# perda se liquidado ~ penalidade 10% sobre divida (ancora anterior).
def p_star(CR, T_dias, funding_apr, q, g, v_eff=0.0025):
    carry = (CR - 1) * funding_apr * T_dias / 365
    illiq = q * g * (CR - 1)
    need = math.log(CR / 1.1)          # alta de R p/ furar CR=1,1
    max_rise = v_eff * T_dias
    p_liq = max(0.0, 1 - need / max_rise) if max_rise > need else 0.0
    liq = p_liq * 0.10
    delta = 0.002 * T_dias / 30        # demurrage ancora 0,2%/30d
    return {"carry_pct": round(100*carry, 3), "illiq_pct": round(100*illiq, 3),
            "liq_pct": round(100*liq, 3), "delta_pct": round(100*delta, 3),
            "p_star_pct": round(100*(carry+illiq+liq+delta), 3)}

scen = {
 "calmo_CR1.5_30d":      p_star(1.5, 30, 0.079, 0.05, 0.10),
 "queda30_CR1.5_30d":    p_star(1.5, 30, 0.20, 0.30, 0.20),
 "queda50_CR1.5_30d":    p_star(1.5, 30, 0.40, 0.50, 0.30),
 "queda50_CR2.0_30d":    p_star(2.0, 30, 0.40, 0.50, 0.30),
 "queda50_maxi_CR1.5":   p_star(1.5, 30, 0.40, 0.0, 0.30),
 "queda50_CR1.5_7d":     p_star(1.5, 7, 0.40, 0.50, 0.30),
 "queda50_CR1.5_90d":    p_star(1.5, 90, 0.40, 0.50, 0.30),
}
res["p_star_estresse"] = scen

# Oferta: distribuicao declarada de q entre detentores (hipotese):
# 20% maximalistas q=0, 30% q=0,1, 30% q=0,3, 20% q=0,6.
# A premio p, cunha quem tem p*<=p. Fracao da base de detentores ativa.
dist = [(0.20, 0.0), (0.30, 0.1), (0.30, 0.3), (0.20, 0.6)]
for nome, funding, g in [("calmo", 0.079, 0.10), ("queda30", 0.20, 0.20), ("queda50", 0.40, 0.30)]:
    row = {}
    for p in (0.01, 0.03, 0.05, 0.10):
        ativa = sum(w for w, q in dist
                    if p_star(1.5, 30, funding, q, g)["p_star_pct"] / 100 <= p)
        row[f"p={int(p*100)}%"] = round(ativa, 2)
    res.setdefault("fracao_detentores_cunhando", {})[nome] = row

# 2) Teto por identidade: Delta=10% de Q; teto x% de Q por cunhador.
# Stake S_op por identidade (opcao a, ancora S'=5,59 unid. ~ stake do
# operador; aqui stake de cunhador = s * emissao teto, s=10%/50%/100%).
# Custo do stake p/ p*: carrego s*funding*T/365 sobre a emissao.
caps = {}
for x in (0.005, 0.01, 0.02, 0.05, 0.10):
    n_min = math.ceil(0.10 / x)
    caps[f"teto_{x*100:g}%Q"] = {"cunhadores_min_p_Delta10%Q": n_min,
        "emissao_por_cunhador_unid": round(x * Q, 1),
        "btc_travado_por_cunhador_unid_R": round(1.5 * x * Q, 1)}
res["teto_por_identidade"] = caps
stake_cost = {}
for s in (0.1, 0.5, 1.0):
    for funding in (0.079, 0.40):
        stake_cost[f"s={s}_funding={funding}"] = round(100 * s * funding * 30 / 365, 3)
res["custo_stake_pp_em_p_star_30d"] = stake_cost
# Concentracao sem teto: se 1 cunhador faz Delta inteiro, HHI da emissao
# nova =1; com n iguais, 1/n. Participacao no estoque apos Delta=10%Q:
res["concentracao"] = {f"n={n}": {"hhi_emissao_nova": round(1/n, 3),
    "share_estoque_maior_pct": round(100 * (0.10/n) / 1.10, 2)} for n in (1, 2, 5, 10, 20)}

# 3) Cura indexada a R, tau=7d: R sobe ate (1,03)^7-1=23% (teto v=3%/dia)
# ou v_eff bootstrap 0,25%/dia -> 1,8%. Claim indexado face
# 0,1(1+d)*(R_tau/R0); colateral pos-cura 1,2 em unid. divida*R0, mas a
# divida tambem vale R_tau: CR pos-cura = 1,2/(R_tau/R0).
cure = {}
for tau, v in [(1, 0.03), (7, 0.03), (7, 0.0025), (30, 0.0025), (30, 0.03)]:
    rise = (1 + v) ** tau - 1
    cr_pos = 1.2 / (1 + rise)
    # claim indexado (d=2%) como fracao do colateral em sats:
    claim_frac = 0.1 * 1.02 * (1 + rise) / 1.2
    # claim nao indexado: curador recebe 0,102 fixo; em unid. divida*R_tau
    # vale 0,102/(1+rise): perda real do curador vs face prometida.
    cure[f"tau={tau}d_v={v*100:g}%"] = {
        "alta_R_pct": round(100*rise, 1), "CR_pos_cura": round(cr_pos, 3),
        "claim_indexado_frac_colateral_pct": round(100*claim_frac, 1),
        "perda_curador_sem_index_pct": round(100*(1 - 1/(1+rise)), 1)}
res["cura_indexada_R"] = cure

OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
print(json.dumps(res, indent=1, ensure_ascii=False))
