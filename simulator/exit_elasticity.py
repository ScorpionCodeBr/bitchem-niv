"""BitChem: o desconto observado gera a propria oferta de saida?

Pergunta deixada pela rodada de 13:43: la, a oferta de saida q era fixa e
o desconto de limpeza no crash -70% / tau 30d fechava sempre abaixo do
teto de 20%. Mas o desconto visivel pode virar sinal: ver 6% de desconto
faz mais gente querer sair, e o desconto de limpeza sobe atras. Esta
rodada fecha o laco: oferta de saida como funcao do desconto observado,

    E(delta) = min(posicoes estaveis, E0 * exp(eta * max(0, delta-delta_ref)))

com E0 = oferta fundamental do nanocosmo (q_i por perfil, contracao 1/3,
como nas rodadas anteriores), delta_ref = 1,54% (desconto de limpeza sem
risco residual, rodada de 13:43) e eta = elasticidade de corrida
declarada e varrida (eta=10: cada +10pp de desconto multiplica a saida
por e^1 = 2,7x). Capacidade de compra como em 13:43: caixa interno
(alfa 25%) + pool externo phi(delta - delta_put), delta_put = put sobre
o colateral (CR pos-crash 120%, tau 30d, lambda varrido). Reguas reais
de hoje (2026-12-13): BTC US$ 47.689,58 as 17:11 UTC (exchange de referência BTC/USDT
via feed de mercado; fiat so termometro), IVOL ~67,0% a.a. (percentil 97 do
ano), funding mediano +0,0039%/8h as 13:50 UTC (9 venues; forward ~
spot). Vol realizada 30d 92,39% como estresse declarado. Crash -70%
sobre CR de genese 400% e cenario declarado, nao evidencia (marco zero).

Ponto fixo: menor delta em [0, 20%] com capacidade >= E(delta); fila =
nenhum delta ate o teto de 20% fecha. Contamos tambem cruzamentos
multiplos (sinal de C-E) e a elasticidade critica eta* acima da qual o
ponto fixo some, por bisseccao. Sensibilidade: delta0 da curva externa
(5% central das rodadas anteriores; 15% = externo exige muito mais
desconto para comprometer caixa) e pool (0,1x/0,5x/2x das posicoes
estaveis).

Segundo braco: resgate em fila transparente com rateio pro-rata (sem
vantagem de correr primeiro). Decomposicao declarada: eta = eta_fund +
eta_panico; no rateio, o payoff nao depende da ordem de chegada, logo o
componente de panico some (eta_efetivo = eta*(1-s), s = fracao de
panico varrida em 50/80/100%). Testamos se isso restaura o ponto fixo
nos cantos em que a corrida sequencial (primeiro que chega leva tudo)
gera fila. Nenhum preco inventado: delta emerge de E0, da put com vol
real de hoje e das curvas declaradas/varridas.
"""
import json
import math
from pathlib import Path

from niv_c_auction import clients, SHRINK, SPREAD_REAL
from residual_put_discount import put_discount
from trust_binary import ALPHA

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "exit_elasticity_2026-12-13.json"

CR_POST = 1.20          # crash declarado -70% sobre CR genese 400%
TAU_DAYS = 30.0
SIGMAS = {"ivol_hoje_67": 0.67, "rv30_9239": 0.9239}
LAMBDAS = (1.0, 2.0, 3.0)
POOLS = (0.1, 0.5, 2.0)
DELTA0S = (0.05, 0.15)
ETAS = (0.0, 2.0, 5.0, 10.0, 15.0, 20.0, 30.0, 40.0, 60.0)
DELTA_REF = 0.0154      # limpeza sem risco residual (13:43)
DELTA_CAP = 0.20
STEP = 0.0001


def internal_curve(cs):
    """(limiares ordenados, capacidade interna acumulada) p/ busca binaria."""
    pts = sorted((SPREAD_REAL + c["ra"] * 0.01, ALPHA * c["dry"]) for c in cs)
    thresholds, prefix, acc = [], [], 0.0
    for thr, vol in pts:
        acc += vol
        thresholds.append(thr)
        prefix.append(acc)
    return thresholds, prefix


def capacity(curve, pool, delta_min, delta0, delta):
    import bisect
    thresholds, prefix = curve
    i = bisect.bisect_right(thresholds, delta)
    cap = prefix[i - 1] if i else 0.0
    if delta > delta_min:
        cap += pool * (1 - math.exp(-(delta - delta_min) / delta0))
    return cap


def exit_demand(e0, stable_total, eta, delta):
    return min(stable_total,
               e0 * math.exp(eta * max(0.0, delta - DELTA_REF)))


def clearing(curve, e0, stable_total, pool, delta_min, delta0, eta):
    """Menor delta <= teto com capacidade >= demanda; None = fila."""
    crossings = 0
    prev_sign = None
    found = None
    n = int(DELTA_CAP / STEP)
    for i in range(n + 1):
        delta = i * STEP
        gap = (capacity(curve, pool, delta_min, delta0, delta)
               - exit_demand(e0, stable_total, eta, delta))
        sign = 1 if gap >= 0 else -1
        if prev_sign is not None and sign != prev_sign:
            crossings += 1
        prev_sign = sign
        if gap >= 0 and found is None:
            found = delta
    return found, crossings


def eta_critical(curve, e0, stable_total, pool, delta_min, delta0):
    """Maior eta (bisseccao) que ainda fecha ate o teto; None se nem eta=0."""
    if clearing(curve, e0, stable_total, pool, delta_min, delta0, 0.0)[0] is None:
        return None
    lo, hi = 0.0, 200.0
    if clearing(curve, e0, stable_total, pool, delta_min, delta0, hi)[0] is not None:
        return hi  # fecha ate no teto da busca
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if clearing(curve, e0, stable_total, pool, delta_min, delta0, mid)[0] is not None:
            lo = mid
        else:
            hi = mid
    return lo


def main():
    state, cs = clients()
    stable_total = sum(c["stable"] for c in cs)
    curve = internal_curve(cs)
    e0 = sum(c["stable"] * c["q"] for c in cs) * (1 - SHRINK)
    grid = []
    for sigma_name, sigma in SIGMAS.items():
        put = put_discount(CR_POST, sigma, TAU_DAYS)
        for lam in LAMBDAS:
            delta_min = lam * put  # CR pos > 100%: intrinseco zero
            for pool_mult in POOLS:
                pool = pool_mult * stable_total
                for delta0 in DELTA0S:
                    row = {"sigma_regime": sigma_name, "sigma": sigma,
                           "lambda": lam, "pool_mult": pool_mult,
                           "delta0": delta0,
                           "put_risk_neutral": round(put, 4),
                           "delta_min": round(delta_min, 4),
                           "eta_critical": None, "by_eta": {}}
                    ec = eta_critical(curve, e0, stable_total, pool,
                                      delta_min, delta0)
                    row["eta_critical"] = round(ec, 2) if ec is not None else None
                    for eta in ETAS:
                        delta, crossings = clearing(
                            curve, e0, stable_total, pool, delta_min, delta0, eta)
                        row["by_eta"][f"{eta:g}"] = {
                            "clearing_discount": round(delta, 4) if delta is not None else None,
                            "queue_at_cap20": delta is None,
                            "crossings": crossings,
                            "exit_volume_at_clearing": (
                                round(exit_demand(e0, stable_total, eta, delta), 1)
                                if delta is not None else None)}
                    grid.append(row)
    # Braco rateio pro-rata: cantos em que a corrida sequencial gera fila
    prorata = []
    for row in grid:
        for eta in ETAS:
            if not row["by_eta"][f"{eta:g}"]["queue_at_cap20"]:
                continue
            pool = row["pool_mult"] * stable_total
            entry = {"sigma_regime": row["sigma_regime"],
                     "lambda": row["lambda"], "pool_mult": row["pool_mult"],
                     "delta0": row["delta0"], "eta_sequential": eta,
                     "eta_critical": row["eta_critical"], "by_panic_share": {}}
            for s in (0.5, 0.8, 1.0):
                eta_eff = eta * (1 - s)
                delta, _ = clearing(curve, e0, stable_total, pool,
                                    row["delta_min"], row["delta0"], eta_eff)
                entry["by_panic_share"][f"{s:g}"] = {
                    "eta_effective": round(eta_eff, 2),
                    "clearing_discount": round(delta, 4) if delta is not None else None,
                    "queue_at_cap20": delta is None}
            prorata.append(entry)
    result = {"round": state["rounds"],
              "btc_usd_thermometer": state["last_btc_usd"],
              "stable_total": round(stable_total, 1),
              "exit_volume_fundamental_e0": round(e0, 1),
              "anchors": {"cr_post": CR_POST, "tau_days": TAU_DAYS,
                          "delta_ref": DELTA_REF, "delta_cap": DELTA_CAP,
                          "alpha_internal": ALPHA, "spread_real": SPREAD_REAL},
              "grid": grid, "prorata_queue_arm": prorata}
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(f"round={state['rounds']} stable={stable_total:.1f} e0={e0:.1f}")
    for row in grid:
        if row["lambda"] == 2.0:
            cells = " ".join(
                f"eta{eta:g}:{'FILA' if row['by_eta'][f'{eta:g}']['queue_at_cap20'] else format(row['by_eta'][f'{eta:g}']['clearing_discount']*100,'.2f')+'%'}"
                for eta in ETAS)
            print(row["sigma_regime"], "pool", row["pool_mult"],
                  "d0", row["delta0"], "dmin", f"{row['delta_min']*100:.2f}%",
                  "eta*=", row["eta_critical"], "|", cells)
    print("prorata cases:", len(prorata))


if __name__ == "__main__":
    main()
