"""BitChem rodada 2026-12-15 22:13 -03: fronteira k* + stake anti-Sybil.

Proximo passo nomeado as 21:43, depois que tres bases contemporaneas
falharam (mediana pura perde para maioria lenta; teto escalar e teto
condicionado a assimetria punem regime e honesto): o teto de
participacao por grupo/operador entra como peca estrutural.
(1) Fronteira exata k* do conluio lento p=0,125 sob mediana pura,
    k=6..11 em M=21 (margem conhecida: -0,03 com 8, +0,20 com 10,
    de grades anteriores), com honesto@k e regime parcial na mesma
    corrida pareada (mesmos paineis/sementes de 20:13-21:43).
(2) Adversario que fragmenta identidade (Sybil) para furar o teto:
    precificar, em unidades do proprio modelo, o stake minimo por
    operador que torna o ganho liquido do conluio fragmentado <= 0.
    Dois canais declarados, sem inventar preco de mercado:
    (a) carry apenas (stake travado, sem gatilho de corte): custo
        por horizonte = S * r, r = custo de oportunidade por
        horizonte (cenarios declarados 0,1% / 1% / 3,8% -- 3,8% e a
        regua anual de emprestimo estavel ja usada no nanocosmo, so
        vale se o horizonte de 480j for ~1 ano, o que nao esta
        estabelecido);
    (b) corte (slash) com probabilidade q por horizonte de deteccao
        do controle comum + perda do stake: custo esperado = S * q.
        q nao e medido aqui: nao existe hoje mecanismo de deteccao
        de controle comum nesta grade; q e cenario declarado.
    Dois atacantes: do zero (monta k identidades, paga carry em
    todas) e incumbente no teto (ja tem k* slots legitimos com
    stake pago, fragmenta para k>k*, paga carry so nas extras --
    o ganho incremental e o que precisa ser anulado).
Criterio nomeado as 21:43: existe k* >= 6 com os tres limites
cumpridos (p=0,125@k* <= 0, regime <= ~1,3, honesto@k* <= ~0,3) E
stake minimo finito e declarado => teto de participacao + mediana
pura vira a forma e o ataque seguinte e a franquia sobre ela; se
k* < 6 ou o stake necessario explodir, duvida real para o autor do projeto.
Hipotese declarada, nao evidencia; marco zero intacto.
"""
import json
from multiprocessing import Pool
from pathlib import Path
from alarm_imbalance import calibrate_symmetric, NPAN
from alarm_combined import calibrate_residual, M, HP, SG
from alarm_energy_continuous import calibrate
from alarm_asym_cap import run_scenario, form_units

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "alarm_cap_frontier_2026-12-15.json")
KS = list(range(6, 12))
NAMES = (["fab_iid", "honesto", "regime_parcial_rho05"]
         + [f"intensidade_p125_g{k}" for k in KS])
R_SCEN = (0.001, 0.01, 0.038)
Q_SCEN = (0.01, 0.05, 0.10, 0.50, 1.00)


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    kk, hs, _ = calibrate_residual()
    _, hs_sym, _ = calibrate_symmetric()
    cal = calibrate(kk, hs)
    with Pool(4) as pool:
        results = pool.map(run_scenario,
                           [(nm, kk, hs_sym, cal, None, None)
                            for nm in NAMES])
    scen = {nm: out for nm, out, _ in results}
    form = "integral_pares_mediana"
    _, _, fab_units, _, fab_gross = form_units(scen, "fab_iid", form)
    scale = fab_gross / fab_units
    _, hon_units, _, _, _ = form_units(scen, "honesto", form)
    _, _, reg_units, _, _ = form_units(scen, "regime_parcial_rho05", form)
    fronteira = {}
    for k in KS:
        nm = f"intensidade_p125_g{k}"
        g_units, h_units, _, g_gross, _ = form_units(scen, nm, form)
        conf = scale * g_units
        fronteira[k] = {
            "bruto_por_membro": round(g_gross, 4),
            "confisco_por_membro": round(conf, 4),
            "liquido_por_membro": round(g_gross - conf, 4),
            "liquido_total_grupo": round(k * (g_gross - conf), 4),
            "confisco_honesto_por_operador": round(scale * h_units, 4)}
    liq = {k: fronteira[k]["liquido_por_membro"] for k in KS}
    k_star = max([k for k in KS if liq[k] <= 0], default=None)
    honesto_fora = scale * hon_units
    # Precificacao do stake (unidades do modelo, por horizonte 480j).
    stake = {}
    if k_star is not None and k_star < max(KS):
        # Atacante do zero: S >= max_k liquido_k / custo_unitario.
        pior = max(liq[k] for k in KS if k > k_star)
        # Incumbente no teto: ganho incremental por identidade extra.
        incr = max((k * liq[k] - k_star * liq[k_star]) / (k - k_star)
                   for k in KS if k > k_star)
        stake = {
            "pior_liquido_por_membro_acima_do_teto": round(pior, 4),
            "ganho_incremental_por_identidade_extra_incumbente":
                round(incr, 4),
            "carry_apenas_S_min_do_zero": {
                f"r={r}": round(pior / r, 3) for r in R_SCEN},
            "carry_apenas_S_min_incumbente": {
                f"r={r}": round(incr / r, 3) for r in R_SCEN},
            "slash_S_min_do_zero": {
                f"q={q}": round(pior / q, 3) for q in Q_SCEN},
            "slash_S_min_incumbente": {
                f"q={q}": round(incr / q, 3) for q in Q_SCEN},
            "referencias_unidades": {
                "confisco_honesto_fora_regime_por_horizonte":
                    round(honesto_fora, 4),
                "bruto_fabricante_iid_por_horizonte": round(fab_gross, 4),
                "bruto_p125_por_membro": fronteira[KS[-1]][
                    "bruto_por_membro"]},
            "onus_carry_honesto_no_S_min": (
                "por construcao, o carry por horizonte de cada "
                "operador honesto no S minimo iguala o ganho por "
                "membro anulado (do zero) ou o ganho incremental "
                "por identidade extra (incumbente)")}
    res = {"nanocosmo_rounds": state["rounds"], "paineis": NPAN,
           "M": M, "horizonte_janelas": HP, "sigma": SG,
           "calibracao": cal, "forma": "mediana pura (pares)",
           "escala_unidade": round(scale, 6),
           "confisco_honesto_fora_regime": round(honesto_fora, 4),
           "confisco_regime_parcial": round(scale * reg_units, 4),
           "fronteira_p125": {str(k): fronteira[k] for k in KS},
           "k_estrela": k_star,
           "stake_anti_sybil": stake}
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
