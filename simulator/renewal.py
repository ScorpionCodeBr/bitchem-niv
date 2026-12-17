"""BitChem: renovação anual da VOL fina (duas camadas) em caminho adverso.

Hipótese declarada (rodada 2026-12-13 06:43), cenário "se isso, então
isso": após um crash, a nova venda da VOL fina rende menos prêmio porque
o pool encolheu — a máquina de prêmio é pró-cíclica? Por 1 NIV sênior
(crédito = 1, unidade estável): pool V em valor (começa 4,0), reserva R
em BTC (valor acompanha o BTC). A cada ano vende-se a fatia fina de
espessura e=min(1/3, V/2) como call de strike K=V-e, prêmio BS acima do
NAV vai para a reserva. No fim do ano o BTC varia pelo caminho declarado;
o comprador recebe max(V'-K,0) tirado do pool; sênior recebe min(1, V'+R');
tomador fica com o resíduo do pool acima de 1 (mezzanine). Comparação:
mesmo caminho sem vender VOL (prêmio zero). Régua sigma = IVOL real
0,666, sensibilidade 0,49. Caminhos são hipóteses, não evidência.
"""
import json
from pathlib import Path
from two_layer import bs_call

OUT = (Path(__file__).resolve().parents[1] / "state"
       / "simulator_state" / "renewal_2026-12-13.json")

PATHS = {
    "crash_-50_depois_plano": [-0.50, 0.0, 0.0, 0.0, 0.0],
    "queda_-30_x3_depois_plano": [-0.30, -0.30, -0.30, 0.0, 0.0],
    "crash_-75_recupera_+50_x2": [-0.75, 0.50, 0.50, 0.0, 0.0],
    "plano_5_anos": [0.0] * 5,
    "alta_+50_x2_depois_plano": [0.50, 0.50, 0.0, 0.0, 0.0],
}


def run(path, sigma=0.666, sell=True):
    v, reserve, premia, buyer_pnl = 4.0, 0.0, [], 0.0
    for r in path:
        premium = 0.0
        if sell and v > 0.05:
            e = min(1 / 3, v / 2)
            price = bs_call(v, v - e, sigma, 1.0)
            premium = price - e
            reserve += premium
            premia.append(round(premium, 4))
            k = v - e
        else:
            price, k = 0.0, None
        v *= (1 + r)
        reserve *= (1 + r)  # reserva em BTC cai/sobe junto
        if k is not None:
            payoff = max(v - k, 0.0)  # k em valor pré-variação: strike fixo
            # payoff limitado ao pool; sai do pool para o comprador
            payoff = min(payoff, v)
            v -= payoff
            buyer_pnl += payoff - price
    senior = min(1.0, v + reserve)
    return {"premia_por_ano": premia, "pool_final": round(v, 4),
            "reserva_final": round(reserve, 4),
            "senior_recebe": round(senior, 4),
            "haircut_senior_pct": round(100 * (1 - senior), 2),
            "tomador_residuo": round(max(v - 1.0, 0.0), 4),
            "comprador_pnl_acumulado": round(buyer_pnl, 4)}


def main():
    rows = {}
    for name, path in PATHS.items():
        rows[name] = {"com_venda_sigma_ivol": run(path),
                      "sem_venda": run(path, sell=False),
                      "com_venda_sigma_049": run(path, sigma=0.49)}
    OUT.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    for name, r in rows.items():
        print(name, json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    main()
