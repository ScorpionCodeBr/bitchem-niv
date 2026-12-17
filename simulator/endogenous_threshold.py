"""BitChem: limiar T endogeno do comprador externo = margem de resgate.

Pergunta deixada pela rodada de 12:43: o que separa fechar de nao fechar
no crash e a distancia entre o CR pos-crash e o limiar T que o capital
externo exigir -- e T era hipotese solta (110-180%). Esta rodada
endogeneiza T: o comprador externo que entra no crash fica exposto a
nova queda do BTC durante o prazo tau ate o resgate/liquidacao dele
completar. Ele exige CR_pos >= T com T = 1/(1-x), x = queda adicional
temida no prazo. Com queda lognormal de volatilidade sigma (regua real
de hoje) e confianca z: x = 1 - exp(-z*sigma*sqrt(tau)), logo
T = exp(z*sigma*sqrt(tau)).

Reguas reais de 2026-12-13 (buscadas nesta rodada):
- IVOL (vol implicita 30d das opcoes de BTC): 66,51% a.a. as 16:08 UTC
  (percentil 97 do ano: dia de estresse, nao dia normal).
- Vol realizada 30d reportada junto: 92,39% a.a. (regua de estresse
  extremo, declarada).
- Regime calmo declarado: 42% a.a. (media do IVOL ate novembro,
  reportada hoje; hipotese de regime, nao evidencia do projeto).
- Funding perp BTC: +0,0000%/8h as 12:31 UTC (longs e shorts neutros).

Prazo tau varrido: 1 hora (resgate quase instantaneo, operacional),
1 dia, 7 dias, 30 dias. Confianca z: 1,0 / 1,645 (95%) / 2,33 (99%).
Crash declarado -50%/-70% sobre CR de genese 400% (CR pos 200%/120%),
como nas rodadas anteriores. O desconto de limpeza e a probabilidade
de fila reusam trust_binary.py (transparencia, sigma de percepcao 0,
pool externo 0,5x/2x, alfa interno 25%, delta0 5%).
Tambem calculamos: CR de genese necessario para sobreviver ao crash
com cada (tau, z, sigma) e o crash maximo sobrevivivel com CR 400%.
Nenhum preco inventado: T emerge da vol real de hoje e do prazo.
"""
import json
import math
from pathlib import Path

from niv_c_auction import clients, SHRINK
from trust_binary import clearing, prob_queue

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "endogenous_threshold_2026-12-13.json"

CR_GENESIS = 4.0
SIGMAS = {"calmo_42": 0.42, "ivol_hoje_6651": 0.6651, "rv30_9239": 0.9239}
TAUS_DAYS = {"1h": 1 / 24, "1d": 1.0, "7d": 7.0, "30d": 30.0}
ZS = (1.0, 1.645, 2.33)


def threshold(sigma, tau_days, z):
    return math.exp(z * sigma * math.sqrt(tau_days / 365.0))


def main():
    state, cs = clients()
    stable_total = sum(c["stable"] for c in cs)
    exit_vol = sum(c["stable"] * c["q"] for c in cs) * (1 - SHRINK)
    grid = []
    for sigma_name, sigma in SIGMAS.items():
        for tau_name, tau in TAUS_DAYS.items():
            for z in ZS:
                t = threshold(sigma, tau, z)
                row = {"sigma_regime": sigma_name, "sigma": sigma,
                       "tau": tau_name, "z": z, "T": round(t, 4),
                       "max_crash_survivable_cr400": round(1 - t / CR_GENESIS, 4)}
                for crash in (0.50, 0.70):
                    cr_post = CR_GENESIS * (1 - crash)
                    p = 1.0 if cr_post > t else 0.0
                    row[f"cr_genesis_needed_crash{int(crash*100)}"] = round(t / (1 - crash), 3)
                    for pool_mult in (0.5, 2.0):
                        pool = pool_mult * stable_total
                        delta = clearing(cs, exit_vol, pool, p)
                        row[f"crash{int(crash*100)}_pool{pool_mult}"] = {
                            "enters": bool(p),
                            "clearing_discount": round(delta, 4) if delta is not None else None,
                            "prob_queue": round(prob_queue(cs, exit_vol, pool, p), 4)}
                grid.append(row)
    result = {"round": state["rounds"], "btc_usd_thermometer": state["last_btc_usd"],
              "stable_total": round(stable_total, 2), "exit_volume": round(exit_vol, 2),
              "anchors": {"cr_genesis": CR_GENESIS, "sigmas": SIGMAS,
                          "taus_days": TAUS_DAYS, "zs": list(ZS),
                          "ivol_source": "exchange de opções de referência IVOL 66.51% 2026-12-13 16:08 UTC",
                          "funding_btc_perp_8h": 0.0},
              "grid": grid}
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(f"stable={stable_total:.1f} exit={exit_vol:.1f}")
    for g in grid:
        if g["z"] in (1.645, 2.33):
            print(g["sigma_regime"], g["tau"], "z", g["z"], "T", g["T"],
                  "maxcrash", g["max_crash_survivable_cr400"],
                  "CRgen-70", g["cr_genesis_needed_crash70"],
                  "c50p0.5", g["crash50_pool0.5"], "c70p0.5", g["crash70_pool0.5"])


if __name__ == "__main__":
    main()
