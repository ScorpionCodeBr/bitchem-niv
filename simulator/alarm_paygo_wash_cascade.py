"""BitChem: wash de f + cascata de saida sob pay-as-you-go (2026-12-16).

Ataque nomeado as 11:13: o desenho que sobreviveu (rebate com teto no
custo objetivo em dinheiro pago no lote, um fluxo/lote, pool pro-rata
paygo do f da janela) pode ser lavado? Pagar f para si mesmo via
reciclagem de taxa do operador/cartel, manufaturar multa com
liquidacao hedgeada/self-liquidation, e a prociclicidade paygo
(coverage 12,5-50% no crash honesto) quebra o incentivo de continuar
justamente no crash (cascata de saida)? Opcao (a) do autor do projeto.
Ancoras: f=0,974, h=0,5 eventos/T0, inflow honesto H=h*f=0,487/T0,
asym 0,62-1,04, LOCKED=2,68, aluguel 4,71%/ano, T0=7d, cartel 11/21,
rotacao capada 0,42/T0 pelo balde E. Cenarios declarados, nao
evidencia; marco zero respeitado.

Tres resultados estruturais:
1) Wash puro e nulo: claim <= pago e pool = soma dos pagos => payout
   pro-rata devolve exatamente o pago. Lucro so existe sobre o que
   NAO reivindica: forfeiture phi (honesto que sai/nao continua perde
   o rebate) e o teto do wash e phi*H. Wash nao cria dinheiro; colhe
   abandono. Mas phi sobe no crash (saida), logo o teto do wash sobe
   justamente quando o pool importa.
2) Reciclagem via operador reabre: se fracao alfa do f vai aos
   operadores (pro-rata stake) em vez do pool, cartel 11/21 recupera
   alfa*11/21 do proprio f E reivindica rebate sobre o f bruto:
   claim > custo liquido. Lucro por unidade wash = alfa*11/21 -
   diluicao; com alfa=1 (f todo operador, pool de outra fonte) e
   wash grande, colhe ate o pool inteiro pagando 10/21 liquido.
   Self-liquidation idem: multa = bonus do liquidante (identidade do
   cartel) => custo objetivo liquido ~0, rebate sobre multa bruta e
   lucro puro ate o teto do pool/forfeiture. Teto tem de ser sobre
   custo LIQUIDO de qualquer retorno ao grupo -- nao observavel sob
   pseudonimos (mesmo muro de sempre), ou multa fora do teto.
3) Cascata: coverage paygo tem feedback NEGATIVO via claims (quem sai
   nao reivindica, coverage dos que ficam sobe) mas feedback POSITIVO
   via eventos (saida -> desconto/liquidez -> mais lotes na banda ->
   mais eventos -> coverage cai). Loop gain g = eta * eps onde eta =
   elasticidade eventos/saida e eps = elasticidade saida/coverage.
   Cascata (g>=1) exige eta*eps>=1; com eps plausivel 0,5-2 (declarado,
   nao medido), eta>=0,5-2. Sem mercado, eta nao e observavel: o
   desenho nao pode prometer que nao cascateia. Amortecedor que nao
   depende de eta: coverage com piso financiado por reserva
   pre-acumulada em tempo calmo (suavizacao intertemporal), ao preco
   de reintroduzir estoque que o wash colhe via forfeiture.
"""
import json
from pathlib import Path

F0, H_RATE, LOCKED, RENT = 0.974, 0.5, 2.68, 0.0471
H = H_RATE * F0            # inflow honesto de f por T0 = 0.487
ASYM = (0.62, 1.04)
T0_YR = 7 / 365
CARTEL = 11 / 21

out = {}

# 1) Wash puro: paga W de f, reivindica W; honesto paga H, reivindica
# (1-phi)H (phi sai e perde). Pool = H+W. Payout wash pro-rata.
out["wash_puro_colhe_forfeiture"] = {}
for phi in (0.0, 0.25, 0.5, 0.75):
    row = {}
    for W in (H, 2 * H, 10 * H, 100 * H):
        claims = (1 - phi) * H + W
        payout = W / claims * (H + W)
        row[f"W={W/H:.0f}H"] = {"lucro": round(payout - W, 4),
                                "teto_phiH": round(phi * H, 4)}
    # carrego do capital wash: f pago fica travado ~1 janela (declarado)
    row["carrego_W=10H_1T0"] = round(RENT * 10 * H * T0_YR, 5)
    out["wash_puro_colhe_forfeiture"][f"phi={phi}"] = row

# 2a) Reciclagem operador: alfa do f aos operadores, (1-alfa) ao pool.
# Cartel paga W, recupera alfa*CARTEL*W como operador, reivindica W
# (teto bruto) sobre pool (1-alfa)(H+W); honesto reivindica (1-phi)H.
out["reciclagem_operador"] = {}
for alfa in (0.25, 0.5, 1.0):
    for phi in (0.0, 0.5):
        row = {}
        for W in (H, 10 * H):
            pool = (1 - alfa) * (H + W)
            claims = (1 - phi) * H + W
            payout = W / claims * pool if claims else 0
            lucro = payout + alfa * CARTEL * W - W
            row[f"W={W/H:.0f}H"] = {"payout_rebate": round(payout, 4),
                                    "recuperado_operador": round(alfa * CARTEL * W, 4),
                                    "lucro_liquido": round(lucro, 4)}
        out["reciclagem_operador"][f"alfa={alfa},phi={phi}"] = row
# Nota alfa=1: pool paygo = 0, rebate zero; o lucro acima so existe se
# pool vier de outra fonte (reserva/demurrage). Registrado no verdict.

# 2b) Self-liquidation: multa p sobre divida D, bonus do liquidante
# b=p (identidade do cartel), hedge short cobre perda de colateral
# (funding real ~0,004%/8h, declarado). Custo liquido ~ carrego;
# rebate reivindica p sobre pool paygo H (+p se multa alimenta pool).
out["self_liquidation"] = {}
for D in (2.68, 10.0, 38.0):
    for p_rate in (0.05, 0.13):
        p = p_rate * D
        # multa alimenta o pool; honesto reivindica (1-phi)H, phi=0.5
        phi = 0.5
        pool = H + p
        payout = p / ((1 - phi) * H + p) * pool
        carry = RENT * D * T0_YR
        out["self_liquidation"][f"D={D},multa={p_rate:.0%}"] = {
            "multa_bruta": round(p, 3), "rebate_colhido": round(payout, 3),
            "custo_liquido_carry": round(carry, 4),
            "lucro": round(payout - carry, 3),
            "teto": "phi*H + fracao da propria multa reciclada"}

# 3) Cascata paygo. coverage c = pool/claims. Crash honesto:
# eventos x m, f x g => c0 = g/m (11:13: 0,125-0,5).
# Continuacao: fracao que fica s(c) = s0 * c^eps (declarado).
# Feedback claims: claims ~ s => c sobe quando s cai (estabiliza).
# Feedback eventos: eventos ~ (1-s)^eta via desconto (desestabiliza).
# Loop gain aproximado g_loop = eta*eps*(1-s)/... reportamos limiar
# eta*eps >= 1 e s(c) nas coberturas de crash.
out["cascata_paygo"] = {"coverage_crash": {}, "fracao_que_fica_s0=0.9": {},
                        "limiar_cascata": "eta*eps >= 1"}
for m, g in ((2, 1.0), (2, 0.5), (4, 1.0), (4, 0.5)):
    out["cascata_paygo"]["coverage_crash"][f"eventos_x{m}_f_x{g}"] = round(g / m, 3)
for eps in (0.5, 1.0, 2.0):
    out["cascata_paygo"]["fracao_que_fica_s0=0.9"][f"eps={eps}"] = {
        f"c={c}": round(0.9 * c ** eps, 3) for c in (0.5, 0.25, 0.125)}
for eps in (0.5, 1.0, 2.0):
    out["cascata_paygo"][f"eta_minimo_cascata_eps={eps}"] = round(1 / eps, 2)
# Piso de coverage via reserva: manter c>=0,8 num crash x4/f x0,5 por
# 1 T0 exige reserva = 0,8*claims_crash - pool_crash, claims base =
# outflow estacionario 0,35-0,81 (11:13) x4.
out["piso_coverage_reserva"] = {}
for outflow in (0.35, 0.81):
    claims_crash = 4 * outflow
    pool_crash = 0.5 * H
    for c_floor in (0.5, 0.8):
        out["piso_coverage_reserva"][f"outflow={outflow},piso={c_floor}"] = {
            "reserva_por_T0_crash": round(max(0.0, c_floor * claims_crash - pool_crash), 3),
            "T0_calmos_de_H_para_acumular": round(
                max(0.0, c_floor * claims_crash - pool_crash) / H, 2)}

out["verdict"] = (
    "Wash puro de f e nulo por construcao (claim<=pago, pool=soma dos "
    "pagos, payout devolve o pago); o lucro do wash e exatamente a "
    "colheita do forfeiture: teto phi*H (phi=0,5: 0,244/T0; phi=0,75: "
    "0,365/T0, perto do teto de rotacao 0,42), com carrego irrisorio "
    "(0,0044/T0 a W=10H). Wash nao cria dinheiro, colhe abandono -- "
    "mas phi sobe no crash, logo o teto do wash e maximo quando o "
    "pool mais importa, e quem paga e o honesto que saiu. Dois furos "
    "reabrem claim>custo liquido: (i) reciclagem operador -- alfa do "
    "f aos operadores devolve alfa*11/21 ao cartel que tambem "
    "reivindica sobre o bruto -- mas com pool=(1-alfa)(H+W) o wash "
    "grande perde (alfa=0,5, phi=0,5, W=10H: -1,04/T0; so W=1H, "
    "alfa=0,25, phi=0,5 lucra +0,064, que e forfeiture disfarcado); "
    "o furo so abre se o pool vier de OUTRA fonte (demurrage/reserva) "
    "enquanto o f vai aos operadores: ai claim bruto + recuperacao "
    "alfa*11/21 e duplo mergulho sem custo. (ii) self-liquidation -- "
    "multa=bonus do liquidante do cartel + hedge => custo liquido "
    "~carrego (0,002-0,034) e rebate sobre multa bruta colhe "
    "0,22-5,17 conforme D/multa (multa alimenta o pool: recicla a "
    "propria multa e ainda colhe phi*H), teto "
    "phi*H mais reciclagem da propria multa. Correcao: f 100% ao pool "
    "(operador pago por demurrage delta, como em 01:13, nunca por "
    "fatia do f), multa FORA do teto de rebate (so f conta), e "
    "forfeiture nao vai ao pool pro-rata -- vai a reserva de piso ou "
    "queima, senao e premio ao wash. Cascata: coverage paygo "
    "estabiliza via claims (quem sai nao reivindica) e desestabiliza "
    "via eventos (saida->desconto->mais banda); cascata exige "
    "eta*eps>=1 (eps=1: eta>=1; eps=2: eta>=0,5) e eta nao e "
    "observavel sem mercado -- nao da para prometer que nao "
    "cascateia. A c=0,125 e eps=1-2, ficam 11%/1,4% (s0=0,9): o "
    "incentivo de continuar de fato quebra no crash severo. "
    "Amortecedor sem eta: piso de coverage 0,5-0,8 financiado por "
    "reserva pre-acumulada (0,46-2,35 por T0 de crash x4 = 0,9-4,8 "
    "T0 calmos de H), que e suavizacao intertemporal -- reintroduz "
    "estoque, colhivel via forfeiture se o desenho acima falhar. "
    "Rotacao segue capada 0,42/T0 pelo balde E. Proximo ataque: "
    "reserva de piso como alvo (governanca do saque, corrida ao piso "
    "no crash, quem decide c_floor) e eta via desenho (saida em "
    "janelas/lotes quebra o feedback eventos?).")

if __name__ == "__main__":
    p = (Path(__file__).resolve().parents[1] / "state" /
         "simulator_state" / "alarm_paygo_wash_cascade_2026-12-16.json")
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))
