"""BitChem — share sNIV minimo que sustenta o spread (2026-12-17 04:13 -03).

Marco nomeado as 03:43: quanto do estoque Q precisa estar em sNIV
emprestado para o spread retido de 0,366% de Q/ano (cenario da v1.1)
existir — e, invertendo, para cobrir o custo total do ledger a cada
escala/regua. Decomposicao herdada de spread_reserve.py (2026-12-13,
taxas de mercado da epoca, nao preco inventado): tomador paga 4,47%/ano;
sNIV recebe 3,28 (mercado cheio, retido 1,19 pp) ou ~0 (detentor-zero,
retido 4,47); tomador barato paga 2,00 e sNIV ~0 (retido 2,00).
Cenario extra declarado: sNIV precisa pagar a regua estavel 3,8%/ano
(a mesma que precifica o canal LSP: 3% de Q x 3,8% = 0,114% de Q/ano),
retido = 4,47-3,8 = 0,67 pp. Demanda nao medida: share necessario e
condicao, nao previsao. Marco zero: forward; fiat so termometro.
Tambem avanca o nanocosmo forward pelo retorno real do BTC desde a
rodada anterior (formulas diarias de nanocosm.py, dt=0,5/24 de dia).
"""
import json
import math
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "state" / "simulator_state"
OUT = BASE / "share_sniv_minimo_2026-12-17.json"
FWD = BASE / "nanocosm_forward.json"

BTC_HOJE, BTC_ANT = 45121.25, 45176.10  # exchange de referência BTC/USDT via feed de mercado 07:12 UTC
SPREAD_ALVO = 0.366  # % de Q/ano, cenario v1.1
# custo total % de Q/ano da v1.1, por regua e escala
CUSTO = {"lending": {38: 0.3226, 100: 0.2573, 1000: 0.2213},
         "estavel": {38: 0.4273, 100: 0.3620, 1000: 0.3260}}
# retido por unidade emprestada, pp/ano (tomador - sNIV)
RETIDO = {"mercado_cheio_4.47-3.28": 1.19,
          "detentor_zero_4.47-0": 4.47,
          "tomador_barato_2.00-0": 2.00,
          "sNIV_regua_estavel_4.47-3.80": 0.67}
CR = 2.0  # sobrecolateralizacao de referencia: colateral = CR x divida


def avanca_nanocosmo():
    st = json.loads(FWD.read_text())
    assert abs(st["last_btc_usd"] - BTC_ANT) < 0.01, st["last_btc_usd"]
    r = BTC_HOJE / BTC_ANT - 1
    dt = 0.5 / 24
    fee_daily = 0.038 / 365
    niv_ret = (0.10 * r - dt * (0.03 * math.log(st["niv_index"])
                                + 0.10 * st["premium"]))
    vol_ret = max(-0.9, 2.2 * r - fee_daily * 4 * dt)
    asset_ret = {"BTC": r, "NIV": niv_ret, "VOL": vol_ret,
                 "sNIV": niv_ret + fee_daily * 0.7 * dt,
                 "bNIV": niv_ret * 0.5 - fee_daily * dt}
    lev = {"especulador": 1.8, "tomador": 1.4, "maximalista": 1.2}
    antes = sum(c["wealth"] for c in st["clients"]) + st["reserve_pool"]
    # share sNIV observado no nanocosmo (ponderado por riqueza): so
    # referencia interna da simulacao, nao demanda real.
    tot = sum(c["wealth"] for c in st["clients"] if not c.get("bankrupt"))
    share_sniv_obs = sum(c["wealth"] * c["w"]["sNIV"]
                         for c in st["clients"]
                         if not c.get("bankrupt")) / tot
    for c in st["clients"]:
        if c.get("bankrupt"):
            continue
        port = sum(c["w"][a] * asset_ret[a] for a in asset_ret)
        port *= lev.get(c["kind"], 1.0)
        gain = c["wealth"] * port
        c["wealth"] += gain
        c["pnl"] += gain
        c["peak"] = max(c["peak"], c["wealth"])
        c["max_dd"] = min(c["max_dd"], c["wealth"] / c["peak"] - 1)
        assert abs(sum(c["w"].values()) - 1.0) < 1e-6
        if c["wealth"] < 0.15 * c["initial"]:
            c["bankrupt"] = True
            st["reserve_pool"] += max(c["wealth"], 0.0)
            c["wealth"] = 0.0
            c["w"] = {a: 0.0 for a in asset_ret}
    st["niv_index"] *= (1 + niv_ret)
    st["premium"] = max(-0.08, min(0.08, st["premium"] * (1 - 0.05 * dt)))
    st["last_btc_usd"] = BTC_HOJE
    st["last_update"] = datetime.now(timezone.utc).isoformat()
    st["rounds"] += 1
    FWD.write_text(json.dumps(st))
    depois = sum(c["wealth"] for c in st["clients"]) + st["reserve_pool"]
    return {"rodada": st["rounds"], "retorno_btc_pct": round(100 * r, 4),
            "niv_index": round(st["niv_index"], 4),
            "vivos": sum(1 for c in st["clients"] if not c.get("bankrupt")),
            "falencias": sum(1 for c in st["clients"] if c.get("bankrupt")),
            "riqueza_total": round(depois, 2),
            "riqueza_antes": round(antes, 2),
            "share_sniv_observado_nanocosmo_pct": round(100 * share_sniv_obs, 1)}


def share_minimo(alvo_pct_q, retido_pp):
    """share de Q emprestado p/ retido gerar alvo: share = alvo/retido."""
    return alvo_pct_q / retido_pp  # fracao de Q


def main():
    nano = avanca_nanocosmo()
    res = {"btc_real": BTC_HOJE, "btc_anterior": BTC_ANT,
           "nanocosmo": nano, "share_para_spread_0.366": {},
           "share_para_cobrir_custo": {}}
    for nome, retido in RETIDO.items():
        s = share_minimo(SPREAD_ALVO, retido)
        res["share_para_spread_0.366"][nome] = {
            "retido_pp_ano": retido,
            "share_sniv_emprestado_pct_de_Q": round(100 * s, 1),
            "colateral_travado_pct_de_Q_CR2": round(100 * CR * s, 1),
            "viavel_share_ate_100pct": s <= 1.0}
        # utilizacao: se so u dos depositos sNIV empresta, deposito
        # necessario = share/u; a u=0,5 dobra.
        res["share_para_spread_0.366"][nome][
            "deposito_pct_de_Q_se_utilizacao_50pct"] = round(200 * s, 1)
    for regua, escalas in CUSTO.items():
        for q, custo in escalas.items():
            chave = f"{regua}_Q={q}xP"
            res["share_para_cobrir_custo"][chave] = {
                "custo_pct_q_ano": custo,
                **{nome: round(100 * share_minimo(custo, retido), 1)
                   for nome, retido in RETIDO.items()}}
    # Teto estrutural: share emprestado nao passa de Q (nem de deposito
    # x utilizacao); retido minimo p/ spread existir mesmo com 100% de Q
    # emprestado = 0,366 pp; p/ cobrir custo a 38xP regua estavel, 0,427.
    res["retido_minimo_pp_se_100pct_emprestado"] = {
        "spread_0.366": SPREAD_ALVO,
        "custo_38xP_estavel": CUSTO["estavel"][38]}
    # Sensibilidade: taxa do tomador necessaria se share for dado
    # (sNIV recebe 3,28 mercado cheio): tomador = 3,28 + 0,366/share.
    res["taxa_tomador_p_spread_se_sNIV_recebe_3.28"] = {
        f"share_{int(100*s)}pct": round(3.28 + SPREAD_ALVO / s, 2)
        for s in (0.1, 0.2, 0.308, 0.5, 0.77)}
    for v in res["share_para_spread_0.366"].values():
        assert v["share_sniv_emprestado_pct_de_Q"] > 0
    res["veredito"] = (
        "PASSOU COM RESSALVA como condicao de demanda: o spread de "
        "0,366% de Q/ano nao e parametro livre — exige share emprestado "
        "de 30,8% de Q no cenario mercado-cheio (retido 1,19pp), 18,3% "
        "com tomador barato e sNIV a zero, 8,2% se detentor aceita ~0 "
        "com tomador a 4,47, e 54,6% se sNIV precisar pagar a regua "
        "estavel de 3,8%/ano (retido 0,67pp; a utilizacao de 50% o "
        "deposito necessario passa de 100% de Q: impossivel). Cobrir "
        "so o custo a Q=38xP pede 27,1% (regua lending) a 35,9% (estavel) "
        "no mercado-cheio. Colateral travado a CR=2: 61,5% de Q no "
        "mercado-cheio. Ou seja: quem financia a estabilidade e o "
        "detentor que aceita rendimento baixo — se ele exigir regua "
        "estavel, o spread nao fecha em escala nenhuma sem tomador "
        "pagando bem acima de 4,47. Ressalva: taxas de 2026-12-13, "
        "demanda real nao medida, share do nanocosmo e interno.")
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
