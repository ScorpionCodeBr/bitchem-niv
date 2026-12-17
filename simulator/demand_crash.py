"""BitChem: demanda estavel durante crash longo x escada de escrow.

Pergunta deixada pela rodada de 17:13: a escada T=12m compra tempo, mas
numa depressao de 12 meses com 100% de nao-renovacao o gap externo
esvazia (cobertura 0,13x). A aposta implicita e que a demanda estavel
encolhe via resgates ordenados na mesma velocidade. Mas ha forca
contraria: detentores de BTC fugindo para a estabilidade AUMENTAM a
demanda (e a promessa) no crash. Qual lado vence, com que velocidade,
e quem paga?

Base real/declarada:
- Composicao por personalidade lida do nanocosmo forward de hoje
  (rodada 24, BTC US$ 48.003,94 as 20:41 UTC, exchange de referência via feed de mercado;
  funding exchange de referência +0,0052%/8h as 20:20 UTC, +5,64% APR, longs pagando
  shorts). Estaveis (NIV+sNIV) e BTC por perfil sao escalados para a
  demanda estavel 702 da rodada 22 (promessa pool 0,5x pos-crash -50%,
  k=1,00, escrow necessario 702, interno 94, gap externo 608).
  O reservatorio interno de BTC dos proprios clientes escala junto.
- Escada T=12m da rodada anterior, com buffer 1,33x sobre o gap
  (desenho custeado ~1,01%/ano) e sem buffer; nao-renovacao de 100%
  dos vencidos durante todo o crash (pior caso declarado).
  Cobertura(t) = (94 + buffer*608*(1-t/12)) / D(t), k=1.
- Cenarios hipoteticos declarados de drawdown (ancorados no preco
  real de hoje, nao evidencia): -50% em 3 meses e platô; -70% em
  6 meses e platô; -50% lento em 12 meses.

Parametros inventados declarados (fluxos mensais, derivados dos
tracos das personalidades de nanocosm.py: aversao a risco ra,
preferencia por estabilidade sp, fome de rendimento yh, momentum mo,
necessidade de liquidez lq):
- Fuga para estabilidade (entrada): h_in = 0,25 * (sp+/2,5) * d por
  mes sobre o valor de mercado RESTANTE do BTC do perfil, onde d e o
  drawdown vivido. Quem tem sp<=0 (especulador, maximalista) nao foge
  para a NIV. O reservatorio encolhe com o proprio crash: converter
  BTC a -50% compra metade da NIV que compraria antes.
- Resgate por liquidez: h_liq = lq * 0,03 * d por mes sobre o
  estavel do perfil (comerciante lq=2,0 e o maior; volume de negocio
  e despesas fora do sistema apertam no crash).
- Compra do fundo (saida): quem tem mo>0 vende fracao
  mo * 0,5 * (queda incremental do mes) do seu estavel para comprar
  BTC barato (especulador mo=1,5; maximalista 0,5; tomador 0,3).
- Resgate forcado de alavancados: (alavancagem-1) * 0,15 * queda
  incremental (especulador 1,8x, tomador 1,4x, maximalista 1,2x,
  os mesmos de nanocosm_forward.py).
- Erosao de confianca: h_conf = 0,04 * max(0, 1-cobertura) *
  (sp+/2,5) por mes: quem mais valoriza estabilidade e quem mais
  sai quando a cobertura visivel cai abaixo de 1.
- Sensibilidade: multiplicadores 0,5x/1x/2x separados para entradas
  e saidas. Nenhum coeficiente e medido; a pergunta e a ordem de
  grandeza e a assimetria dos reservatorios.

Variante externa declarada: fuga de detentores de BTC fora do
nanocosmo a 2%/mes ou 5%/mes da demanda inicial nos 6 primeiros
meses (reservatorio externo nao e limitado pelos 220 internos).

Dois regimes de emissao:
- Sem teto: entrada aumenta D (e a promessa) livremente.
- Com teto de emissao sobre o escrow travado (rodadas 15:43/16:43):
  D nunca passa de cobertura=1 via emissao nova; se resgates abrem
  espaco abaixo do teto, a fila de entrada preenche de volta ate o
  teto. Ou seja: com fila, resgate nao encolhe a promessa.
"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "demand_crash_2026-12-13.json"
FWD = json.loads((BASE / "state" / "simulator_state"
                  / "nanocosm_forward.json").read_text())
from nanocosm import PERSONALITIES

DEMAND0, INTERNAL, GAP = 702.0, 94.0, 608.0
LEVERAGE = {"especulador": 1.8, "tomador": 1.4, "maximalista": 1.2}
SCENARIOS = {"-50%_em_3m": (0.50, 3), "-70%_em_6m": (0.70, 6),
             "-50%_em_12m": (0.50, 12)}


def composition():
    alive = [c for c in FWD["clients"] if not c["bankrupt"]]
    stable = {k: sum(c["wealth"] * (c["w"]["NIV"] + c["w"]["sNIV"])
                     for c in alive if c["kind"] == k)
              for k in PERSONALITIES}
    btc = {k: sum(c["wealth"] * c["w"]["BTC"]
                  for c in alive if c["kind"] == k)
           for k in PERSONALITIES}
    scale = DEMAND0 / sum(stable.values())
    return ({k: v * scale for k, v in stable.items()},
            {k: v * scale for k, v in btc.items()})


def run(scenario, buffer, capped, mult_in=1.0, mult_out=1.0, ext_rate=0.0):
    depth, months = SCENARIOS[scenario]
    S, B = composition()          # B em unidades pre-crash
    D = sum(S.values())
    cum_in = cum_out = 0.0
    path = []
    d_prev = 0.0
    for t in range(1, 13):
        d = depth * min(t / months, 1.0)
        dd = d - d_prev
        escrow = INTERNAL + buffer * GAP * max(0.0, 1 - t / 12)
        coverage = escrow / D if D > 0 else None
        inflow = outflow = 0.0
        newS, newB = {}, {}
        for k, (ra, sp, yh, mo, lq) in PERSONALITIES.items():
            h_in = mult_in * 0.25 * max(sp, 0) / 2.5 * d
            # valor de mercado do BTC restante ja caiu (1-d)
            flow_in = min(h_in, 0.9) * B[k] * (1 - d)
            h_out = mult_out * (lq * 0.03 * d
                                + max(mo, 0) * 0.5 * dd
                                + (LEVERAGE.get(k, 1.0) - 1) * 0.15 * dd
                                + 0.04 * max(0.0, 1 - coverage)
                                * max(sp, 0) / 2.5)
            flow_out = min(h_out, 0.9) * S[k]
            inflow += flow_in
            outflow += flow_out
            newS[k] = S[k] - flow_out + flow_in
            newB[k] = B[k] - (flow_in / (1 - d) if d < 1 else 0.0)
        # fuga externa: detentores de BTC fora do nanocosmo entram a
        # ext_rate da demanda inicial por mes nos 6 primeiros meses
        ext_flow = ext_rate * DEMAND0 if t <= 6 else 0.0
        if ext_flow:
            newS["conservador"] += ext_flow
            inflow += ext_flow
        if capped:
            # teto: emissao nova so ate cobertura 1; fila preenche
            # resgates ate o teto, nunca acima dele
            cap = escrow  # k=1
            allowed_in = max(0.0, cap - (D - outflow))
            if inflow > allowed_in and inflow > 0:
                frac = allowed_in / inflow
                # corta proporcionalmente: devolve o excedente ao BTC
                for k in PERSONALITIES:
                    ra, sp, yh, mo, lq = PERSONALITIES[k]
                    h_in = mult_in * 0.25 * max(sp, 0) / 2.5 * d
                    flow_in = min(h_in, 0.9) * B[k] * (1 - d)
                    cut = flow_in * (1 - frac)
                    newS[k] -= cut
                    newB[k] += cut / (1 - d) if d < 1 else 0.0
                if ext_flow:
                    newS["conservador"] -= ext_flow * (1 - frac)
                inflow = allowed_in
        S, B = newS, newB
        D = sum(S.values())
        cum_in += inflow
        cum_out += outflow
        path.append({"month": t, "drawdown": round(d, 3),
                     "demand": round(D, 1), "escrow": round(escrow, 1),
                     "coverage": round(escrow / D, 3) if D else None,
                     "inflow": round(inflow, 1),
                     "outflow": round(outflow, 1)})
        d_prev = d
    return {"scenario": scenario, "buffer": buffer, "capped": capped,
            "mult_in": mult_in, "mult_out": mult_out, "ext_rate": ext_rate,
            "demand_0": DEMAND0,
            "demand_3m": path[2]["demand"], "demand_6m": path[5]["demand"],
            "demand_12m": path[11]["demand"],
            "coverage_3m": path[2]["coverage"],
            "coverage_6m": path[5]["coverage"],
            "coverage_12m": path[11]["coverage"],
            "cum_inflow": round(cum_in, 1), "cum_outflow": round(cum_out, 1),
            "stable_by_kind_12m": {k: round(v, 1) for k, v in S.items()},
            "path": path}


def main():
    S, B = composition()
    rows = []
    for scenario in SCENARIOS:
        for buffer in (1.0, 1.33):
            for capped in (False, True):
                rows.append(run(scenario, buffer, capped))
    sens = []
    for mi in (0.5, 1.0, 2.0):
        for mo_ in (0.5, 1.0, 2.0):
            sens.append(run("-50%_em_3m", 1.33, False, mi, mo_))
            sens.append(run("-50%_em_3m", 1.33, True, mi, mo_))
    ext = [run("-50%_em_3m", 1.33, capped, ext_rate=rate)
           for rate in (0.02, 0.05) for capped in (False, True)]
    result = {
        "round": FWD["rounds"], "btc_usd_thermometer": FWD["last_btc_usd"],
        "funding_reference_exchange_8h": 0.000052,
        "demand0": DEMAND0, "internal": INTERNAL, "gap": GAP,
        "stable_by_kind_scaled": {k: round(v, 1) for k, v in S.items()},
        "btc_reservoir_by_kind_scaled": {k: round(v, 1)
                                         for k, v in B.items()},
        "btc_reservoir_total": round(sum(B.values()), 1),
        "required_demand_for_coverage1": {
            f"month_{t}": {"buffer_1.0": round(INTERNAL + GAP * (1 - t / 12), 1),
                           "buffer_1.33": round(INTERNAL + 1.33 * GAP * (1 - t / 12), 1)}
            for t in (3, 6, 12)},
        "rows": rows, "sensitivity": sens, "external_inflow": ext,
    }
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(f"demanda0={DEMAND0} reservatorio BTC interno={sum(B.values()):.1f} "
          f"({sum(B.values())/DEMAND0:.0%} da demanda)")
    for k in PERSONALITIES:
        print(f"  {k:13s} estavel={S[k]:6.1f}  BTC={B[k]:6.1f}")
    print("demanda exigida p/ cobertura 1: " +
          str(result["required_demand_for_coverage1"]))
    for r in rows:
        print(f"{r['scenario']:12s} buffer={r['buffer']} teto={r['capped']!s:5s} "
              f"D3={r['demand_3m']} D6={r['demand_6m']} D12={r['demand_12m']} "
              f"cob3={r['coverage_3m']} cob6={r['coverage_6m']} "
              f"cob12={r['coverage_12m']} entra={r['cum_inflow']} "
              f"sai={r['cum_outflow']}")
    for r in ext:
        print(f"externo {r['ext_rate']:.0%}/mes teto={r['capped']!s:5s} "
              f"D6={r['demand_6m']} D12={r['demand_12m']} cob6={r['coverage_6m']} "
              f"cob12={r['coverage_12m']} entra={r['cum_inflow']}")
    for r in sens:
        print(f"sens teto={r['capped']!s:5s} in_x{r['mult_in']} out_x{r['mult_out']} "
              f"D6={r['demand_6m']} D12={r['demand_12m']} cob12={r['coverage_12m']}")


if __name__ == "__main__":
    main()
