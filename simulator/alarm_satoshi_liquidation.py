"""BitChem: liquidacao sem preco externo, so premio em satoshis (2026-12-16).

Ataque nomeado as 13:43. Separar tres usos de "preco":
 (1) gatilho de liquidacao: CR_sat = colateral_sats / (divida_NIV * R),
     R = resgate em sats/NIV (genese 2.000 sats). Tudo on-chain, sem
     BTC/fiat: solvencia em BTC nao precisa de oraculo.
 (2) cunhagem: CR_sat minimo na emissao, idem.
 (3) mover R para estabilidade de poder de compra: e aqui que entra
     informacao externa -- ou o premio interno (preco de mercado da
     NIV em sats vs R), controlador tipo uma moeda reflexiva histórica.
Perguntas precificadas:
 A) capacidade: manter NIV estavel em fiat com BTC caindo f exige
    R x 1/(1-f); CR_sat cai na mesma razao. Queda maxima absorvivel
    ate CR_liq: f_max = 1 - CR_liq/CR0. CR0 alto compra estabilidade.
 B) identificacao: premio sobe tanto se BTC cai (fuga p/ estavel)
    quanto se demanda por NIV sobe com BTC parado. Resposta otima
    difere (subir R vs cunhar mais a R constante); premio sozinho
    nao distingue -- erro de resposta vira desvio de R.
 C) manipulacao do premio: capital p/ mover premio x num pool de
    profundidade f*Q e ~x*f*Q (capital amarrado, rodada 13:43);
    perda realizada se reverter ~capital*x/2. Ganho: bonus de
    liquidacao sobre divida empurrada alem do limiar (densidade de
    CR declarada) ou liquidacao evitada suprimindo o premio.
    Comparar com delta*Q do feed (10,71 a delta=0,5%) e stake 61,49.
 D) cascata autorreferente: subir R derruba CR_sat de todos; fracao
    liquidada por alta de R alimenta venda de colateral/premio.
Ancoras: Q=38P=2142, P=56,37, stake11=61,49, fracao liquida 0,654,
CR_liq 1,1/1,5 (05:43), pi=13% na banda (05:43). Cenarios declarados
(CR0, profundidade, bonus, densidade), nao evidencia; marco zero ok.
"""
import json
from pathlib import Path

P, Q, STAKE11, LIQUID = 56.37, 38 * 56.37, 61.49, 0.654
DEBT = LIQUID * Q
out = {}

# A) capacidade de absorcao: f_max e CR residual apos quedas
out["queda_max_absorvivel"] = {
    f"CR0_{cr0}_CRliq_{cl}": round(1 - cl / cr0, 3)
    for cr0 in (1.5, 2.0, 3.0, 4.0) for cl in (1.1, 1.5) if cr0 > cl}
out["R_multiplicador_e_CR_residual"] = {
    f"queda_BTC_{f}": {"R_x": round(1 / (1 - f), 3),
                       **{f"CR0_{cr0}": round(cr0 * (1 - f), 2)
                          for cr0 in (1.5, 2.0, 4.0)}}
    for f in (0.25, 0.5, 0.75)}

# B) identificacao: mesmo premio +x, duas causas, respostas opostas.
# Se causa=demanda e controlador sobe R em x: NIV aprecia x em fiat
# sem BTC mexer (desvio criado). Se causa=queda BTC de f=x/(1+x) e
# controlador so cunha: NIV cai f em fiat (desvio nao corrigido).
out["erro_identificacao_premio"] = {
    f"premio_{x}": {"desvio_se_subir_R_sem_queda_pct": round(100 * x, 2),
                    "desvio_se_nao_subir_R_com_queda_pct":
                        round(100 * x / (1 + x), 2)}
    for x in (0.01, 0.05, 0.10)}

# C) manipulacao: capital amarrado e perda se reverter, vs ganho.
# Densidade declarada: CR uniforme em [CR_liq, CR0=4] -> fracao da
# divida a menos de x (relativo) do limiar ~ x*CR_liq/(CR0-CR_liq).
CR_LIQ, CR0 = 1.1, 4.0
for x in (0.01, 0.05, 0.10):
    frac = x * CR_LIQ / (CR0 - CR_LIQ)
    for bonus in (0.05, 0.10):
        gain = bonus * frac * DEBT
        out.setdefault("forcar_liquidacao", {})[f"x_{x}_bonus_{bonus}"] = {
            "fracao_divida_empurrada_pct": round(100 * frac, 2),
            "ganho_bonus": round(gain, 3),
            **{f"capital_prof_{f}Q": round(x * f * Q, 3)
               for f in (0.02, 0.1, 0.5)},
            **{f"perda_se_reverter_prof_{f}Q": round(x * f * Q * x / 2, 4)
               for f in (0.02, 0.1, 0.5)}}
# suprimir premio p/ evitar liquidacao: cartel tomador s da divida
# (05:43: s=5/10% economiza 9,28/18,56 na banda delta=1%); aqui ganho
# = bonus evitado + opcao de recuperacao, teto s*DEBT*bonus.
out["suprimir_premio_ganho_teto_bonus"] = {
    f"s_{s}_bonus_{b}": round(s * DEBT * b, 3)
    for s in (0.05, 0.10) for b in (0.05, 0.10)}
out["comparacao_delta_Q_feed"] = {f"delta_{d}": round(d * Q, 2)
                                  for d in (0.005, 0.01, 0.02)}

# D) cascata: alta de R de x derruba CR; fracao liquidada (mesma
# densidade) e colateral vendido ~ fracao*DEBT*CR_liq; se venda
# pressiona premio com impacto 1/profundidade, ganho de laco.
for x in (0.05, 0.10, 0.25):
    frac = x * CR_LIQ / (CR0 - CR_LIQ)
    sold = frac * DEBT * CR_LIQ
    out.setdefault("cascata_R", {})[f"alta_R_{x}"] = {
        "fracao_divida_liquidada_pct": round(100 * frac, 2),
        "colateral_vendido": round(sold, 2),
        **{f"impacto_premio_prof_{f}Q_pct": round(100 * sold / (f * Q), 2)
           for f in (0.1, 0.5)}}

if __name__ == "__main__":
    dst = (Path(__file__).resolve().parents[1] / "state"
           / "simulator_state" / "alarm_satoshi_liquidation_2026-12-16.json")
    dst.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))
