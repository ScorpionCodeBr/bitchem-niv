"""Racha de fungibilidade: NIV atestada x nao atestada (rodada 2026-12-14 08:13).

Hipotese declarada, ancorada no estado de hoje; nao e evidencia sobre a NIV.
Continuacao de attestation_layer.py (07:43): selo opcional, custo de ciclo
0,50% (ancora real de pool blindado), desconto da nao atestada d(a)=Dmax*a^2.

Duas correcoes de premissa testadas aqui:
1) Gresham exige aceitacao forcada ao par. Sem par (desconto livre), nao ha
   entesouramento forcado -- ha dois precos e unidade de conta ambigua.
   Com par no caixa, gasta-se primeiro a nao atestada e o comerciante
   recebe quase so a moeda descontada: o haircut cai na receita dele.
2) O desconto d tem teto de arbitragem: nota limpa pode ser atestada por
   0,50%, logo d>0,50% so persiste para notas que falhariam na atestacao.
   Isso concentra o residuo nao atestado (Akerlof): acima de um limiar de
   fracao contaminada t, o mercado da nao atestada desenrola por completo.
"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "fungibility_split_2026-12-14.json"

ATTEST_COST = 0.005          # 0,50% por ciclo, ancora real (07:43)
DMAX = 0.10                  # desconto maximo declarado (cenario central 07:43)
MERCHANT_SHARE_CLEAN = 0.362  # fatia do comerciante na demanda limpa (07:43)


def discount(a, dmax=DMAX):
    return dmax * a * a


def gresham_receipts(a, eps):
    """Aceitacao ao par: propensao relativa de gastar a atestada = eps<1.
    Retorna fracao das receitas do comerciante recebida em nao atestada
    e o haircut sobre a receita ao converter pelo preco de mercado."""
    share_u = (1 - a) / ((1 - a) + a * eps)
    return share_u, share_u * discount(a)


def akerlof_equilibrium(t, loss, cost=ATTEST_COST):
    """t = fracao do estoque que falharia na atestacao (declarado);
    loss = perda se a nota for contaminada (declarado).
    Nota limpa atesta se d>cost. d = P(contaminada|nao atestada)*loss.
    Equilibrio interior: d=cost. Se nem com a=0 isso e possivel
    (t*loss>cost), todas as limpas atestam e o residuo e 100% contaminado."""
    if t * loss > cost:
        return {"regime": "desenrola_completo", "a_limpa_atestada": 1.0,
                "residuo_nao_atestado_frac_estoque": t, "d_residuo": loss}
    # P alvo = cost/loss; P = t/(t+(1-t)(1-a)) -> resolve (1-a)
    p = cost / loss
    one_minus_a = (t / p - t) / (1 - t)
    a = 1 - one_minus_a
    return {"regime": "equilibrio_interior_d_no_teto", "a_limpa_atestada": round(a, 4),
            "residuo_nao_atestado_frac_estoque": round(t + (1 - t) * one_minus_a, 4),
            "d_residuo": cost}


def main():
    res = {"custo_atestacao": ATTEST_COST, "dmax": DMAX, "gresham_par": {}, "akerlof": {}}
    for a in (0.16, 0.22, 0.31, 0.5, 0.72):
        for eps in (0.1, 0.25):
            share_u, haircut = gresham_receipts(a, eps)
            res["gresham_par"][f"a{a}_eps{eps}"] = {
                "d_pct": round(100 * discount(a), 3),
                "receitas_em_nao_atestada_frac": round(share_u, 4),
                "haircut_receita_comerciante_pct": round(100 * haircut, 3)}
    for loss in (0.10, 0.20, 0.50):
        res["akerlof"][f"loss{loss}"] = {
            "limiar_t_desenrola_pct": round(100 * ATTEST_COST / loss, 2),
            **{f"t{t}": akerlof_equilibrium(t, loss) for t in (0.005, 0.01, 0.02, 0.05)}}
    # Divergencia entre provedores de lista negativa: nota aprovada numa
    # lista e reprovada noutra (fracao declarada) vira terceiro preco.
    res["divergencia_provedores"] = {
        f"delta{delta}_loss{loss}": {"desconto_terceiro_preco_pct": round(100 * delta * loss, 3)}
        for delta in (0.01, 0.05) for loss in (0.20, 0.50)}
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
