"""BitChem: leilão de saída da NIV-c no crash e o D endógeno.

Pergunta deixada pela rodada de 11:13: se, no mês do crash (-50%
declarado), quem ficou na NIV-c (contratível) precisar vender parte da
posição restante no mercado secundário, que desconto sobre o valor de
resgate emerge de um leilão com os caixas do nanocosmo — e esse
desconto vira o D endógeno que acorda a NIV-p (protegida)?

Nenhum preço é inventado: o desconto de limpeza emerge da distribuição
de caixas e aversões dos 300 clientes. Parâmetros de cenário são
declarados e varridos, nunca apresentados como fato:

- q_i = fração da posição restante que o cliente precisa vender no mês
  do crash; proxy declarada da necessidade de liquidez do perfil:
  q = lq/(lq+3) (comerciante 0,40; arbitrador 0,33; tomador 0,25;
  conservador 0,14; fundo 0,11; especulador 0,09; poupador 0,06;
  maximalista 0,03).
- Comprador: caixa seco PÓS-crash, nas mesmas unidades de poder de
  compra do nanocosmo (a posição estável não cai com o BTC; o caixa em
  BTC cai 50% e a VOL cai 90%, teto do retorno da VOL no motor
  forward; bNIV tratado como estável). Correção registrada nesta
  rodada: usar o caixa pré-crash superestimava a capacidade de compra
  em ~2x. Do caixa pós-crash ele aceita comprometer a fração alfa
  (varrida: 10%, 25%, 50%, 75%, 100%). Desconto mínimo exigido por ele:
  delta_i = spread_real (1,19%, régua de hoje) + aversao_i * k, com k
  varrido (0,5%, 1%, 2% por unidade de aversão). Quem exige menos
  desconto entra primeiro; o desconto de limpeza é o do comprador
  marginal que absorve toda a oferta de saída.
- Custo de disrupção endógeno de quem está na NIV-c, por unidade da
  posição estável: C_i = q_i * (1-d) * delta_limpeza, onde d é a
  profundidade da contração (1/3)/(1-f). D endógeno comparável ao D*
  da rodada anterior: D_i = C_i / s_i.
- Disposição a pagar pela proteção (mesma fórmula da rodada anterior,
  com C_i no lugar de D*s_i):
  WTP_i = p_crash * [C_i + spread_real*d*(1-h_i) - p_rec*d*h_i]
  h_i = w_BTC + w_VOL observado; s_i = fração estável observada.
- Ponto fixo: f (fração protegida) -> d -> oferta de saída e delta ->
  WTP -> demanda por proteção f'. Iterado a partir de f=0 e de f=0,60
  para detectar equilíbrios múltiplos (a realimentação positiva
  suspeitada: f sobe, a NIV-c encolhe, o desconto sobe, mais gente
  quer proteção).
"""
import json
from pathlib import Path

from nanocosm import PERSONALITIES

BASE = Path(__file__).resolve().parents[1]
STATE = BASE / "state" / "simulator_state" / "nanocosm_forward.json"
OUT = BASE / "state" / "simulator_state" / "niv_c_auction_2026-12-13.json"

P_CRASH = 0.10        # hipótese declarada (rodadas anteriores)
P_REC = 0.50          # hipótese declarada de recuperação condicional
SPREAD_REAL = 0.0119  # régua real de mercado registrada hoje
SHRINK = 1 / 3
F_MAX = 2 / 3


def clients():
    state = json.loads(STATE.read_text())
    out = []
    for c in state["clients"]:
        if c["bankrupt"]:
            continue
        ra, sp, yh, mo, lq = PERSONALITIES[c["kind"]]
        stable = c["wealth"] * (c["w"]["NIV"] + c["w"]["sNIV"])
        # caixa seco pós-crash (-50% declarado): BTC cai 50%, VOL cai 90%
        dry = c["wealth"] * (0.5 * c["w"]["BTC"] + 0.1 * c["w"]["VOL"]
                             + c["w"]["bNIV"])
        out.append({"kind": c["kind"], "stable": stable, "dry": dry,
                    "h": c["w"]["BTC"] + c["w"]["VOL"],
                    "s": c["w"]["NIV"] + c["w"]["sNIV"],
                    "ra": ra, "q": lq / (lq + 3.0)})
    return state, out


def clearing_discount(cs, exit_volume, alpha, k):
    """Menor desconto que atrai caixa seco suficiente para absorver a saída."""
    if exit_volume <= 0:
        return 0.0, True
    buyers = sorted(cs, key=lambda c: SPREAD_REAL + c["ra"] * k)
    acc = 0.0
    for b in buyers:
        acc += alpha * b["dry"]
        if acc >= exit_volume:
            return SPREAD_REAL + b["ra"] * k, True
    return None, False  # nem todo o caixa seco absorve a saída


def scenario(cs, alpha, k, f_start):
    total_stable = sum(c["stable"] for c in cs)
    f = f_start
    for _ in range(200):
        d = SHRINK / max(1 - f, 1e-9)
        # oferta de saída: quem restou na NIV-c vende q da posição restante;
        # aproximação declarada: composição de q dos que restam = média geral
        exit_vol = (1 - f) * sum(c["stable"] * c["q"] for c in cs) * (1 - d)
        delta, absorbed = clearing_discount(cs, exit_vol, alpha, k)
        if not absorbed:
            return {"alpha": alpha, "k": k, "f_start": f_start,
                    "absorbed": False, "exit_volume": round(exit_vol, 2)}
        demand = 0.0
        for c in cs:
            if c["stable"] <= 0:
                continue
            cost = c["q"] * (1 - d) * delta
            wtp = P_CRASH * (cost + SPREAD_REAL * d * (1 - c["h"])
                             - P_REC * d * c["h"])
            if wtp > 0:
                demand += c["stable"]
        f_new = min(demand / total_stable, F_MAX)
        if abs(f_new - f) < 1e-6:
            f = f_new
            break
        f = f_new
    d = SHRINK / max(1 - f, 1e-9)
    exit_vol = (1 - f) * sum(c["stable"] * c["q"] for c in cs) * (1 - d)
    delta, absorbed = clearing_discount(cs, exit_vol, alpha, k)
    # D endógeno por personalidade no equilíbrio encontrado
    d_endo = {}
    for kind in sorted(set(c["kind"] for c in cs)):
        ks = [c for c in cs if c["kind"] == kind and c["stable"] > 0]
        st = sum(c["stable"] for c in ks)
        if st <= 0:
            continue
        q = sum(c["stable"] * c["q"] for c in ks) / st
        s_ = sum(c["stable"] * c["s"] for c in ks) / st
        d_endo[kind] = round(q * (1 - d) * delta / s_, 4) if s_ > 0 else None
    return {"alpha": alpha, "k": k, "f_start": f_start, "absorbed": True,
            "f_equilibrium": round(f, 4),
            "contraction_depth_d": round(d, 4),
            "exit_volume": round(exit_vol, 2),
            "exit_share_of_stable": round(exit_vol / total_stable, 4),
            "clearing_discount": round(delta, 4),
            "d_endogenous_by_kind": d_endo}


def main():
    state, cs = clients()
    total_stable = sum(c["stable"] for c in cs)
    total_dry = sum(c["dry"] for c in cs)
    # desconto a f=0 (ninguém protegido) para cada combinação declarada
    at_zero = []
    for alpha in (0.10, 0.25, 0.50, 0.75, 1.00):
        for k in (0.005, 0.01, 0.02):
            exit_vol = sum(c["stable"] * c["q"] for c in cs) * (1 - SHRINK)
            delta, absorbed = clearing_discount(cs, exit_vol, alpha, k)
            at_zero.append({"alpha": alpha, "k": k, "absorbed": absorbed,
                            "exit_volume": round(exit_vol, 2),
                            "clearing_discount": round(delta, 4) if delta else None})
    fixed_points = [scenario(cs, alpha, k, f0)
                    for alpha in (0.10, 0.25, 0.50, 0.75, 1.00)
                    for k in (0.005, 0.01, 0.02)
                    for f0 in (0.0, 0.60)]
    result = {"round": state["rounds"],
              "btc_usd_thermometer": state["last_btc_usd"],
              "stable_holdings_total": round(total_stable, 2),
              "dry_powder_total": round(total_dry, 2),
              "params_declared": {"p_crash": P_CRASH, "p_recovery": P_REC,
                                  "real_spread": SPREAD_REAL,
                                  "q_proxy": "lq/(lq+3)"},
              "auction_at_f_zero": at_zero,
              "fixed_points": fixed_points}
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
