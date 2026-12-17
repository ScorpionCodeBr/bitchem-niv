"""BitChem: menu NIV-c (contratível) x NIV-p (protegida da contração).

Hipótese declarada, ancorada no estado forward do nanocosmo (rodada atual).
Nenhum preço é inventado: o spread entre classes emerge das escolhas dos
300 clientes; parâmetros de cenário são declarados e varridos.

Desenho (rodadas de 10:13 e 10:43): pool 4,0 por NIV ao par; crash de -50%
exige encolher a oferta sênior em 1/3 para restaurar 250%. Se a fração
protegida da oferta é f, a classe contratível encolhe d = (1/3)/(1-f) das
suas posições; f máximo = 2/3 (acima disso a NIV-c some inteira e a
proteção quebra). Resgate é em BTC: quem segura o BTC resgatado captura a
recuperação (ganho d*(m-1) se o BTC multiplica por m a partir do fundo);
quem vende na hora paga o spread real de mercado.

Valoração de cada cliente (por unidade da sua posição estável NIV+sNIV),
disposição anual a pagar pela proteção:
  WTP = p_crash * [ D*s + spread_real*d*(1-h) - p_rec*d*(m-1)*h ]
  h = propensão a segurar BTC, proxy observada no nanocosmo (w_BTC + w_VOL)
  s = fração estável da carteira (w_NIV + w_sNIV), proxy de uso como
      unidade de conta; D = custo de perder a unidade de conta no crash,
      parâmetro declarado varrido (não é preço observado).
Equilíbrio: ao spread x, escolhe NIV-p quem tem WTP > x; x limpa o mercado
com f <= 2/3 (teto duro). Demanda a x=0 mede se a proteção gratuita
estouraria o teto (seleção adversa / racionamento).
"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
STATE = BASE / "state" / "simulator_state" / "nanocosm_forward.json"
OUT = BASE / "state" / "simulator_state" / "contraction_menu_2026-12-13.json"

P_CRASH = 0.10        # hipótese declarada (rodada 10:43), não estimativa
P_REC = 0.50          # hipótese declarada de recuperação condicional
M_REC = 2.0           # recuperação x2 a partir do fundo (volta à gênese)
SPREAD_REAL = 0.0119  # régua real de mercado registrada hoje
SHRINK = 1 / 3        # encolhimento total a -50% (pool 4,0 -> 250%)
F_MAX = 2 / 3


def clients():
    state = json.loads(STATE.read_text())
    out = []
    for c in state["clients"]:
        if c["bankrupt"]:
            continue
        stable = c["wealth"] * (c["w"]["NIV"] + c["w"]["sNIV"])
        if stable <= 0:
            continue
        out.append({"kind": c["kind"], "stable": stable,
                    "h": c["w"]["BTC"] + c["w"]["VOL"],
                    "s": c["w"]["NIV"] + c["w"]["sNIV"]})
    return state, out


def wtp(c, f, disruption):
    d = SHRINK / max(1 - f, 1e-9)
    return P_CRASH * (disruption * c["s"]
                      + SPREAD_REAL * d * (1 - c["h"])
                      - P_REC * d * (M_REC - 1) * c["h"])


def demand(cs, f, disruption):
    total = sum(c["stable"] for c in cs)
    return sum(c["stable"] for c in cs if wtp(c, f, disruption) > 0) / total


def equilibrium(cs, disruption):
    # demanda cai com f (d sobe, a opcao de recuperacao da NIV-c vale mais);
    # equilibrio e o ponto fixo demanda(f) = f, com teto duro F_MAX.
    if demand(cs, 0.0, disruption) <= 0:
        f = 0.0
    elif demand(cs, F_MAX, disruption) >= F_MAX:
        f = F_MAX
    else:
        lo, hi = 0.0, F_MAX
        for _ in range(80):
            mid = (lo + hi) / 2
            if demand(cs, mid, disruption) > mid:
                lo = mid
            else:
                hi = mid
        f = (lo + hi) / 2
    total = sum(c["stable"] for c in cs)
    ranked = sorted(cs, key=lambda c: -wtp(c, f, disruption))
    acc, chosen, clearing = 0.0, [], 0.0
    for c in ranked:
        if wtp(c, f, disruption) <= 0:
            break
        if acc + c["stable"] > F_MAX * total:
            clearing = max(wtp(c, f, disruption), 0.0)
            continue
        acc += c["stable"]
        chosen.append(c)
    by_kind = {}
    for k in sorted(set(c["kind"] for c in cs)):
        ks = [c for c in cs if c["kind"] == k]
        prot = sum(c["stable"] for c in chosen if c["kind"] == k)
        by_kind[k] = round(prot / sum(c["stable"] for c in ks), 3)
    return {"disruption_declared": disruption,
            "protected_fraction_f": round(f, 4),
            "demand_at_zero_spread_f0": round(demand(cs, 0.0, disruption), 4),
            "cap_binds": f >= F_MAX - 1e-9,
            "clearing_spread_bps_yr": round(clearing * 10000, 1),
            "contraction_depth_for_niv_c": round(SHRINK / (1 - f), 4),
            "protected_share_by_kind": by_kind}


def main():
    state, cs = clients()
    total_stable = sum(c["stable"] for c in cs)
    sweep = [equilibrium(cs, d) for d in (0.0, 0.01, 0.03, 0.06, 0.10)]
    # extremo oposto da proxy h: perfis estaveis vendem o BTC resgatado na hora
    cs_sell = [{**c, "h": 0.0 if c["kind"] in ("comerciante", "poupador", "conservador") else c["h"]}
               for c in cs]
    sweep_sell = [equilibrium(cs_sell, d) for d in (0.0, 0.01, 0.03, 0.06)]
    # limiar D* por personalidade (d=1/3): custo de disrupcao que torna indiferente
    thresholds = {}
    for k in sorted(set(c["kind"] for c in cs)):
        ks = [c for c in cs if c["kind"] == k]
        st = sum(c["stable"] for c in ks)
        h = sum(c["stable"] * c["h"] for c in ks) / st
        s_ = sum(c["stable"] * c["s"] for c in ks) / st
        thresholds[k] = {"stable_holdings": round(st, 1), "h": round(h, 3),
                         "s": round(s_, 3),
                         "disruption_threshold": round(
                             (P_REC * SHRINK * h - SPREAD_REAL * SHRINK * (1 - h)) / s_, 4)}
    depth_table = {str(f): (round(SHRINK / (1 - f), 4) if f < F_MAX else "quebra")
                   for f in (0.0, 0.25, 0.5, 0.6, 2 / 3, 0.75)}
    result = {"round": state["rounds"], "btc_usd_thermometer": state["last_btc_usd"],
              "stable_holdings_total": round(total_stable, 2),
              "params_declared": {"p_crash": P_CRASH, "p_recovery": P_REC,
                                  "recovery_multiple": M_REC,
                                  "real_spread": SPREAD_REAL, "f_max": round(F_MAX, 4)},
              "depth_by_protected_fraction": depth_table,
              "equilibrium_sweep_h_observed": sweep,
              "equilibrium_sweep_stable_sell_immediately": sweep_sell,
              "disruption_threshold_by_kind": thresholds}
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
