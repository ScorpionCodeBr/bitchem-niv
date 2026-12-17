"""BitChem: camada de atestacao opcional (07:43, 14/12).

Proximo passo deixado em 07:13: modelar a atestacao opcional de
conformidade (prova de inocencia) -- custo para poupador/comerciante,
quanto da demanda limpa ela retem sob estresse de 48%, e a que ponto o
selo vira obrigatorio de fato.

Ancora real de custo (termometro): no sistema real de prova de
inocencia mais usado, entrar e sair do pool blindado custa 0,25% +
0,25% = 0,50% por ciclo, com espera de ~1h na entrada; a prova e
opt-in, gerada contra listas publicas, e quem nao atesta nao e
congelado pelo contrato -- mas os retransmissores recusam notas sem
prova, ou seja, a obrigatoriedade nasce na camada de acesso, nao no
contrato. Regulacao real (UE, a partir de 2027) mira o provedor
regulado, nao o detentor em autocustodia: o selo e exigido pela
contraparte, nao pela moeda.

Hipotese declarada: dois desenhos de selo.
(A) Por nota/ciclo (tipo pool blindado): custo 0,50% por ciclo de
    uso; anualizado pelo spin (giro) de cada perfil. Prazos medios
    de detencao declarados: comerciante 7d, fundo 30d, conservador
    90d, poupador 180d.
(B) Credencial reutilizavel (registro de enderecos atestados): custo
    monetario ~0 e spin livre, mas cria lista revogavel -- quem
    revoga recria o congelamento por exclusao.
Adocao: perfil adota se o custo anual < limiar de utilidade da rodada
07:13 (rendimento que anularia o estigma s: s*sens/(4*yh)). Retencao:
sob a queda de 48% da demanda limpa (ancora pos-sancoes), quem adota
fica; quem nao adota cai 48%. Ponderado pela demanda NIV+sNIV atual
dos perfis limpos no estado forward (somente leitura).
Obrigatoriedade de fato: desconto de saida da NIV nao atestada
d(a)=Dmax*a^2 (a=fracao atestada da demanda; Dmax declarado 5/10/20%),
anualizado no prazo do tomador com premio (90d declarados). Quando o
desconto anualizado passa o premio de 2 p.p./ano que esse tomador paga
pelo atributo nao-congelavel (06:43), ele atesta ou sai: o atributo
morre pelo sucesso do selo. Marco zero: cenario declarado sobre hoje.
"""
import json, math
from pathlib import Path
from nanocosm import PERSONALITIES
from stigma_contamination import SENS, CLEAN, demand

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state/simulator_state/attestation_layer_2026-12-14.json"

CYCLE_COST = 0.005          # 0,25% entrada + 0,25% saida, ancora real
HOLD_DAYS = {"comerciante": 7, "fundo": 30, "conservador": 90, "poupador": 180}
STRESS_DROP = 0.48          # ancora pos-sancoes, rodada 07:13
PREMIUM_PP = 2.0            # premio do tomador pelo nao-congelavel (06:43)
BORROWER_HOLD = 90          # dias, declarado


def main():
    fwd = json.loads((BASE / "state/simulator_state/nanocosm_forward.json").read_text())
    clients, premium = fwd["clients"], fwd["premium"]
    _, base_kind = demand(clients, premium, 0.0)
    # demanda limpa ponderada por riqueza, por perfil
    clean_w = {}
    for c in clients:
        if not c["bankrupt"] and c["kind"] in CLEAN:
            clean_w[c["kind"]] = clean_w.get(c["kind"], 0.0) + c["wealth"] * base_kind[c["kind"]]
    tot_clean = sum(clean_w.values())
    share = {k: v / tot_clean for k, v in clean_w.items()}

    out = {"rodada_forward": fwd["rounds"], "btc_usd_termometro": fwd["last_btc_usd"],
           "custo_ciclo_pct": CYCLE_COST * 100,
           "participacao_demanda_limpa": {k: round(v, 3) for k, v in share.items()},
           "desenho_A_por_nota": {}, "retencao_estresse_48": {}}
    for kind in CLEAN:
        yh = PERSONALITIES[kind][2]
        cost_yr = CYCLE_COST * 365 / HOLD_DAYS[kind] * 100  # p.p./ano
        row = {"prazo_dias": HOLD_DAYS[kind], "spin_ciclos_ano": round(365 / HOLD_DAYS[kind], 1),
               "custo_pp_ano": round(cost_yr, 2)}
        for s in (0.25, 0.5):
            thresh = s * SENS[kind] / (4 * yh) * 100
            row[f"limiar_adocao_s{s}_pp"] = round(thresh, 2)
            row[f"adota_s{s}"] = cost_yr < thresh
        out["desenho_A_por_nota"][kind] = row
    for s in (0.25, 0.5):
        retained = sum(share[k] * (1.0 if out["desenho_A_por_nota"][k][f"adota_s{s}"]
                                   else 1 - STRESS_DROP) for k in CLEAN)
        out["retencao_estresse_48"][f"s{s}"] = {
            "demanda_limpa_retida_frac": round(retained, 3),
            "sem_atestacao_frac": round(1 - STRESS_DROP, 3),
            "f_resultante": round(min(0.5, retained) / retained, 3)}
    # Correcao de premissa: o limiar de utilidade subestima custo em
    # caixa de quem tem yield_hunger baixo (comerciante "adota" pagando
    # 26 p.p./ano). Teste de caixa: o selo so e pagavel do rendimento
    # se custo <= rendimento disponivel (sNIV 2,7%/ano no modelo;
    # regua real de emprestimo estavel 3,8%/ano). Acima disso sai do
    # principal/margem -- inviavel para giro alto.
    for kind in CLEAN:
        c = out["desenho_A_por_nota"][kind]["custo_pp_ano"]
        out["desenho_A_por_nota"][kind]["pagavel_do_rendimento"] = c <= 2.7
    retained_cash = sum(share[k] * (1.0 if out["desenho_A_por_nota"][k]["pagavel_do_rendimento"]
                                    else 1 - STRESS_DROP) for k in CLEAN)
    out["retencao_estresse_48"]["caixa_viavel"] = {
        "demanda_limpa_retida_frac": round(retained_cash, 3),
        "f_resultante": round(min(0.5, retained_cash) / retained_cash, 3),
        "adotam": [k for k in CLEAN if out["desenho_A_por_nota"][k]["pagavel_do_rendimento"]]}
    # Quem paga: se o protocolo subsidia o selo, o custo medio ponderado
    # come a regua de 0,99 p.p./ano (06:13) -- e ela ja tem destino.
    avg_cost = sum(share[k] * out["desenho_A_por_nota"][k]["custo_pp_ano"] for k in CLEAN)
    out["custo_medio_ponderado_pp_ano"] = round(avg_cost, 2)
    out["regua_subsidio_pp_ano"] = 0.99
    # Obrigatoriedade de fato: fracao atestada a* em que o desconto de
    # saida do nao atestado, anualizado, iguala o premio de 2 p.p.
    out["limiar_obrigatoriedade"] = {}
    for dmax in (0.05, 0.10, 0.20):
        # d(a)*365/90 = 2%  ->  a = sqrt(0.02*90/365/dmax)
        a_star = math.sqrt(PREMIUM_PP / 100 * BORROWER_HOLD / 365 / dmax)
        out["limiar_obrigatoriedade"][f"dmax_{int(dmax*100)}pct"] = round(min(a_star, 1.0), 3)
    # Desenho B: credencial reutilizavel. Custo ~0, retencao cheia; o
    # preco e a revogabilidade: probabilidade anual de revogacao p em
    # que a perda esperada (desconto Dmax na saida) iguala o premio.
    out["desenho_B_credencial"] = {
        "retencao_estresse_48_frac": 1.0,
        "p_revogacao_que_anula_premio": {
            f"dmax_{int(d*100)}pct": round(PREMIUM_PP / 100 / d, 3) for d in (0.05, 0.10, 0.20)}}
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
