"""BitChem — alocacao do residuo calmo (2026-12-17 03:43 -03).

Marco nomeado as 03:13: o residuo calmo do ledger v1.1 financia o que
primeiro — tampao Kc, reducao de delta (custo do detentor), escala do
canal ou ancora? Reguas herdadas da v1.1, nada de preco inventado:
spread retido 0,366% de Q/ano; tampao 90d sigma=100 = 0,378% de Q
(params_v1.py kc_tampao_90d_sigma100, reconciliado 2026-12-17 06:12
sob o orcamento de 0,208% de Q/ano; nota historica: o valor anterior
era 0,3654% de Q, do orcamento antigo — propagacao corrigida na
rodada hard 2026-12-17 06:32, sem mudar nenhum outro numero);
canal regua estavel 0,114 vs protocolo de lending de referência BTC 0,0093 (% de Q/ano); ancora
mensal a Q=38xP = 0,210% de Q/ano a 5 sat/vB. Cenarios declarados
(probabilidade anual de estresse, roubo do tampao), nao evidencia.
Marco zero: forward; fiat so termometro. Tambem avanca o nanocosmo
forward pelo retorno real do BTC desde a rodada anterior, com as
formulas diarias de nanocosm.py escaladas por dt=0,5/24 de dia
(declarado; pesos mantidos nesta rodada, sem fluxo novo).
"""
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from params_v1 import get  # noqa: E402  (parametros congelados v1)

BASE = Path(__file__).resolve().parents[1] / "state" / "simulator_state"
OUT = BASE / "alocacao_residuo_2026-12-17.json"
FWD = BASE / "nanocosm_forward.json"

BTC_HOJE, BTC_ANT = 45176.10, 45130.12  # exchange de referência BTC/USDT via feed de mercado 06:42 UTC
SPREAD = 0.366
TAMPAO = get("kc_tampao_90d_sigma100")  # 0,378 % de Q, 90d sigma=100
CANAL_ESTAVEL, CANAL_LENDING = 0.114, 0.0093
ANCORA_MENSAL_38 = 0.21026
# residuos da v1.1 (% de Q/ano), por regua e escala
RESIDUO = {
    "lending": {38: 0.0434, 100: 0.1087, 1000: 0.1447},
    "estavel": {38: -0.0613, 100: 0.0040, 1000: 0.0400},
}


def avanca_nanocosmo():
    st = json.loads(FWD.read_text())
    assert abs(st["last_btc_usd"] - BTC_ANT) < 0.01, st["last_btc_usd"]
    r = BTC_HOJE / BTC_ANT - 1
    dt = 0.5 / 24  # rodada de 30 min, em dias
    fee_daily = 0.038 / 365
    niv_ret = (0.10 * r - dt * (0.03 * math.log(st["niv_index"])
                                + 0.10 * st["premium"]))
    vol_ret = max(-0.9, 2.2 * r - fee_daily * 4 * dt)
    asset_ret = {"BTC": r, "NIV": niv_ret, "VOL": vol_ret,
                 "sNIV": niv_ret + fee_daily * 0.7 * dt,
                 "bNIV": niv_ret * 0.5 - fee_daily * dt}
    lev = {"especulador": 1.8, "tomador": 1.4, "maximalista": 1.2}
    antes = sum(c["wealth"] for c in st["clients"]) + st["reserve_pool"]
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
            "riqueza_antes": round(antes, 2)}


def main():
    nano = avanca_nanocosmo()
    res = {"btc_real": BTC_HOJE, "btc_anterior": BTC_ANT,
           "funding_reference_exchange_pct_8h": 0.0087,  # snapshot 06:25 UTC, sec.
           "nanocosmo": nano, "usos_do_residuo": {}}

    # Uso 1: tampao Kc — anos calmos p/ encher, e fracao apos 1 ano.
    # Uso 2: corte de delta — devolve residuo pp/ano ao detentor, certo.
    # Uso 3: subsidio ao canal — fechar o gap estavel->lending custa
    #        0,1047% de Q/ano para sempre, nao cria ativo.
    # Uso 4: ancora mensal (so a 38xP medido; cai com Q).
    gap_canal = CANAL_ESTAVEL - CANAL_LENDING
    for regua, escalas in RESIDUO.items():
        for q, residuo in escalas.items():
            chave = f"{regua}_Q={q}xP"
            if residuo <= 0:
                res["usos_do_residuo"][chave] = {
                    "residuo_pct_q_ano": residuo,
                    "veredito_local": "sem residuo: nada a alocar"}
                continue
            res["usos_do_residuo"][chave] = {
                "residuo_pct_q_ano": residuo,
                "anos_p_tampao_cheio": round(TAMPAO / residuo, 2),
                "tampao_apos_1_ano_pct_do_alvo":
                    round(100 * residuo / TAMPAO, 1),
                "corte_delta_pp_ano_se_devolvido": residuo,
                "fracao_do_gap_do_canal_que_cobre":
                    round(residuo / gap_canal, 2),
                "fracao_ancora_mensal_38xP_que_cobre":
                    round(residuo / ANCORA_MENSAL_38, 2) if q == 38 else None,
            }

    # Break-even tampao vs corte de delta (cenario declarado): guardar
    # o residuo por 1 ano acumula R% de Q; se estresse sigma=100 de 90d
    # chega com prob. p/ano, o tampao evita ate min(R, TAMPAO) de perda
    # descoberta. Corte de delta vale R certo. Tampao so vence em valor
    # esperado se p x min(R,TAMPAO) > R x (custo de oportunidade do
    # detentor) — com oportunidade = delta evitado, p teria de passar
    # de 1: tampao NUNCA vence em media; vence como seguro contra
    # cauda (bad debt/depeg), nao como retorno. Preco do seguro:
    # R pp/ano de delta nao cortado. Roubo do tampao (honeypot) entra
    # como taxa anual sobre o estoque guardado (cenario 0,1-1%/ano).
    res["breakeven"] = {}
    for p in (0.05, 0.10, 0.25):
        # valor esperado anual do tampao cheio vs preco (residuo a 100xP)
        res["breakeven"][f"p_estresse_{p}"] = {
            "valor_esperado_tampao_cheio_pct_q_ano":
                round(p * TAMPAO, 4),
            "preco_seguro_residuo_100xP_lending": RESIDUO["lending"][100],
            "razao_valor_preco": round(p * TAMPAO / RESIDUO["lending"][100], 2)}
    res["honeypot"] = {
        "tampao_cheio_pct_q": TAMPAO,
        "perda_esperada_roubo_0_1pct_ano_sobre_estoque_pct_q":
            round(0.001 * TAMPAO, 5),
        "perda_esperada_roubo_1pct_ano_sobre_estoque_pct_q":
            round(0.01 * TAMPAO, 5),
        "nota": "estoque pequeno vs L=3% de Q do canal: honeypot do "
                "tampao e 8x menor que o inventario do LSP"}

    # Waterfall proposta (decisao de desenho, nao adotada pelo autor do projeto):
    # residuo < 0,05: devolve (delta/sNIV) — tampao levaria >7 anos;
    # 0,05-0,15: metade tampao, metade devolve ate tampao cheio;
    # tampao cheio: tudo devolve; canal e ancora nunca do residuo
    # (canal = custo permanente sem ativo; ancora = luxo de escala).
    def waterfall(residuo, tampao_atual):
        if residuo <= 0 or tampao_atual >= TAMPAO:
            return {"tampao": 0.0, "devolve_detentor": max(residuo, 0.0)}
        frac = 0.0 if residuo < 0.05 else 0.5
        return {"tampao": round(frac * residuo, 4),
                "devolve_detentor": round((1 - frac) * residuo, 4)}
    res["waterfall_exemplos"] = {
        f"{r}_Q={q}xP": waterfall(v, 0.0)
        for r, esc in RESIDUO.items() for q, v in esc.items()}
    for nome, w in res["waterfall_exemplos"].items():
        regua, q = nome.split("_Q=")
        residuo = RESIDUO[regua][int(q[:-2])]
        assert abs(w["tampao"] + w["devolve_detentor"]
                   - max(residuo, 0.0)) < 1e-3, nome  # conservacao

    res["veredito"] = (
        "PASSOU COM RESSALVA como regra de alocacao: a Q=38xP na regua "
        "barata o residuo (+0,0434% de Q/ano) encheria o tampao "
        "(0,378% de Q) em 8,71 anos (~8,8 com o residuo arredondado "
        "0,043) — seguro que chega depois do incendio provavel; "
        "devolve ao detentor (corte de delta/sNIV). De Q=100xP na "
        "regua barata (+0,1087) o tampao enche em 3,48 anos com o "
        "residuo inteiro (6,95 anos com metade) "
        "— ai metade tampao, metade devolve. "
        "Tampao nunca vence o corte de delta em valor esperado "
        "(p=0,25: valor 0,0945 vs preco 0,109% de Q/ano a 100xP): e "
        "seguro de cauda contra bad debt, preco declarado, nao "
        "retorno. Subsidio ao canal REPROVOU como uso do residuo: "
        "gap de 0,105% de Q/ano para sempre, sem criar ativo, e a "
        "38xP o residuo cobre so 41% dele. Ancora mensal a 38xP "
        "(0,210) tambem nao cabe no residuo (21%). Na regua estavel "
        "so ha residuo de Q=100xP (+0,004, tampao em 94,5 anos: "
        "devolve) — alocacao nao salva escala errada. Ressalvas: "
        "p de estresse e cenario declarado, demanda do detentor por "
        "delta menor vs tampao nao medida, custodia do tampao vira "
        "honeypot pequeno (0,378% de Q).")
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
