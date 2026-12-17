"""BitChem: correções à renovação da VOL fina (rodada 2026-12-13 07:13).

A rodada 06:43 reprovou a renovação anual com strike que reseta para
baixo (crash -75% + recuperação: haircut sênior de 19,3%). Hipótese
desta rodada, nos mesmos 5 caminhos declarados de renewal.py:

1. strike_absoluto: K = 4 - 1/3 fixo para sempre (nunca cai);
2. pausa: não vende enquanto a cobertura V < 2,5;
3. abs_pausa: 1+2 combinadas (correção proposta na rodada anterior);
4. abs_pausa_cap: 1+2 com payoff limitado à espessura e=1/3
   (call spread K/K+e) — a fatia continua fina de verdade.

Contabilidade idêntica à de renewal.py: prêmio = preço BS menos o
valor intrínseco da fatia, vai para a reserva em BTC (sobe/cai junto);
payoff sai do pool para o comprador; sênior = min(1, V+reserva);
tomador = resíduo do pool acima de 1. Réguas sigma 0,666 (IVOL) e
0,49. Caminhos são hipóteses declaradas, não evidência (marco zero).
"""
import json
from pathlib import Path

from renewal import PATHS
from two_layer import bs_call

OUT = (Path(__file__).resolve().parents[1] / "state"
       / "simulator_state" / "renewal_fix_2026-12-13.json")

E = 1 / 3
K_ABS = 4.0 - E
PAUSE_BELOW = 2.5


def run(path, sigma=0.666, mode="abs_pausa"):
    v, reserve, premia, buyer_pnl, sales = 4.0, 0.0, [], 0.0, 0
    for r in path:
        price, k, cap = 0.0, None, None
        sell = mode != "sem_venda" and v > 0.05
        if mode in ("pausa", "abs_pausa", "abs_pausa_cap") and v < PAUSE_BELOW:
            sell = False
        if sell:
            if mode in ("original", "pausa"):
                e = min(E, v / 2)
                k = v - e
                price = bs_call(v, k, sigma, 1.0)
                premium = price - e
            else:
                k = K_ABS
                if mode == "abs_pausa_cap":
                    cap = E
                    price = bs_call(v, k, sigma, 1.0) - bs_call(v, k + E, sigma, 1.0)
                    intrinsic = min(max(v - k, 0.0), E)
                else:
                    price = bs_call(v, k, sigma, 1.0)
                    intrinsic = max(v - k, 0.0)
                premium = price - intrinsic
            reserve += premium
            premia.append(round(premium, 4))
            sales += 1
        v *= (1 + r)
        reserve *= (1 + r)  # reserva em BTC cai/sobe junto
        if k is not None:
            payoff = max(v - k, 0.0)
            if cap is not None:
                payoff = min(payoff, cap)
            payoff = min(payoff, v)
            v -= payoff
            buyer_pnl += payoff - price
    senior = min(1.0, v + reserve)
    return {"vendas": sales, "premia_por_venda": premia,
            "pool_final": round(v, 4), "reserva_final": round(reserve, 4),
            "senior_recebe": round(senior, 4),
            "haircut_senior_pct": round(100 * (1 - senior), 2),
            "tomador_residuo": round(max(v - 1.0, 0.0), 4),
            "comprador_pnl_acumulado": round(buyer_pnl, 4)}


def main():
    modes = ["sem_venda", "original", "strike_absoluto", "pausa",
             "abs_pausa", "abs_pausa_cap"]
    rows = {}
    for name, path in PATHS.items():
        rows[name] = {m: run(path, mode=m) for m in modes}
        rows[name]["abs_pausa_sigma_049"] = run(path, sigma=0.49, mode="abs_pausa")
        rows[name]["abs_pausa_cap_sigma_049"] = run(
            path, sigma=0.49, mode="abs_pausa_cap")
        print(name)
        for m, r in rows[name].items():
            print(" ", m, json.dumps(r, ensure_ascii=False))
    OUT.write_text(json.dumps(rows, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
