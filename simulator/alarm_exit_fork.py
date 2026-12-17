"""BitChem alarm layer, option (a): pricing exit/fork as the defence
(named next attack 2026-12-16 03:43, after genesis selection).

Inherited form: M=21 median operators, cap k=7, S'=5.59 with
deductible, honest cost 0.102/operator/horizon, collusion gain at
k=11 = 5.63/horizon, planting 11 loyal seats costs carry
1.12/horizon with refundable stake 61.49 locked. Genesis selection
does not close (03:43); the Steem anchor said the remedy that worked
was exit (Hive fork). Question: does exit make capture unprofitable,
and what redemption design does that require?

Key structural distinction priced here:
 - A token ledger forks for free; BTC collateral does not duplicate.
   A fork inherits the ledger, not the coins. Exit only defends if
   redemption reaches the collateral WITHOUT the captured median:
   custody threshold > 11 (else capture = custody theft), and a
   settlement price the median cannot poison at the freeze.
 - Individual rage-quit redemption needs no coordination; a fork
   does. They are different defences with different prices.
 - Capping extraction duration is not deterrence if the planter's
   stake is refundable and he owns no franchise value: any positive
   extraction window is profit. Exit must destroy something the
   planter values (stake forfeit on objective mass-exit trigger,
   franchise value) by more than the extraction window pays.

Real anchor fetched this round (2026-12-16): the reference CDP protocol's Emergency
Shutdown. Trigger: deposit-and-burn a threshold of its governance token (50,000 tokens
in the community portal text; raised later by governance) into the
ESM. On trigger the protocol freezes at the last oracle price,
vault owners free excess collateral, and the reference CDP stablecoin holders redeem a
pro-rata share of collateral -- explicitly no-race: same relative
quantity regardless of when they claim. Two lessons imported:
pro-rata no-race kills the bank-run incentive; but freezing at the
LAST ORACLE PRINT is exactly what a captured median poisons, so the
NIV settlement price cannot be the median's last word.

Declared scenarios, not forward evidence; marco zero intact.
Q (NIV stock) is demand, hence scenario multiples of the slash
pool P=56.37; trapped share 34.6% is the nanocosm's emergent
sNIV+bNIV allocation (32.6%+2.0%, round 141), not demand evidence.
"""
import json
from pathlib import Path

M, MAJ, S_DED = 21, 11, 5.59
COST_OP, GAIN, P = 0.102, 5.63, 56.37
CARRY_11 = MAJ * COST_OP            # 1.122 / horizon
STAKE_11 = MAJ * S_DED              # 61.49 refundable
TRAPPED = 0.346                     # sNIV+bNIV, nanocosm round 141


def main():
    out = {}
    print(f"extracao teto={GAIN}/horizonte; carrego plantar 11="
          f"{CARRY_11:.2f}; stake 11={STAKE_11:.2f} reembolsavel\n")

    print("1) taxa de extracao sobre o estoque Q (cenarios):")
    out["extraction_rate"] = {}
    for mult in (1, 10, 38, 100):
        q = mult * P
        rate = GAIN / q
        out["extraction_rate"][f"Q={mult}P"] = {
            "Q": round(q, 1), "rate_per_horizon": round(rate, 5)}
        print(f" Q={mult:>3}xP={q:8.1f}: extracao={100*rate:.3f}% do "
              f"estoque/horizonte")

    print("\n2) saida individual: custo unico e (spread+atraso+rede) vs "
          "extracao recorrente; horizontes ate sair se pagar (Q=38P):")
    q = 38 * P
    out["exit_payback_Q38P"] = {}
    for e in (0.001, 0.005, 0.01, 0.02, 0.05):
        h = e * q / GAIN
        out["exit_payback_Q38P"][f"e={e}"] = round(h, 2)
        print(f" e={100*e:4.1f}%: custo de sair={e*q:7.2f} = "
              f"{h:5.2f} horizontes de extracao teto")
    print(" leitura: saida barata (e<=1%) limita a janela a poucos "
          "horizontes; mas limitar janela nao e dissuadir (item 3).")

    print("\n3) janela de extracao vs lucro do plantador (stake "
          "reembolsavel, sem franquia a perder):")
    out["capture_window"] = {}
    for d in (1, 3, 10, 30):
        profit = (GAIN - CARRY_11) * d
        out["capture_window"][f"d={d}"] = round(profit, 2)
        print(f" deteccao+saida em d={d:>2} horizontes: lucro liquido "
              f"do cartel={profit:7.2f} (positivo p/ qualquer d>0)")
    print(" saida sozinha NAO dissuade quem nao tem franquia/stake a "
          "perder: ela teto a duracao, nao o sinal do lucro.")

    print("\n4) gatilho objetivo de saida em massa com perda do stake "
          "(rage-quit forfeit):")
    breakeven = STAKE_11 / (GAIN - CARRY_11)
    out["mass_exit_forfeit"] = {
        "stake_at_risk_11": round(STAKE_11, 2),
        "breakeven_horizons_undetected": round(breakeven, 1)}
    print(f" se saida em massa objetiva queima/transfere o stake dos "
          f"11 ({STAKE_11:.2f}), captura so lucra se extrair por "
          f">{breakeven:.1f} horizontes sem disparar o gatilho.")
    print(" custo p/ honesto: gatilho falso (corrida por crash do BTC, "
          "sem captura) queima S' do honesto; prob. falsa maxima p/ "
          "nao dobrar o custo honesto:")
    out["false_trigger"] = {}
    for mult_cost in (1, 2, 5):
        p_max = mult_cost * COST_OP / S_DED
        out["false_trigger"][f"cost_x{mult_cost}"] = round(p_max, 4)
        print(f"  tolerar custo honesto x{1+mult_cost}: "
              f"p_falso <= {100*p_max:.2f}%/horizonte")
    print(" gatilho tem de distinguir captura de panico de mercado "
          "(ex.: saida citando desvio da mediana vs preco objetivo "
          "do BTC, nao volume de resgate sozinho) -- senao o honesto "
          "paga o seguro da corrida.")

    print("\n5) preso nao sai: sNIV+bNIV travados (34,6% emergente do "
          "nanocosmo) nao exercem saida instantanea:")
    out["trapped"] = {}
    for mult in (10, 38, 100):
        q = mult * P
        trapped = TRAPPED * q
        out["trapped"][f"Q={mult}P"] = {
            "trapped_value": round(trapped, 1),
            "extraction_pct_of_trapped_per_horizon":
                round(100 * GAIN / trapped, 3)}
        print(f" Q={mult:>3}xP: preso={trapped:8.1f}; extracao teto="
              f"{100*GAIN/trapped:.2f}% do preso/horizonte -- quem "
              f"financia a janela e quem nao pode sair")

    print("\n6) custodia e preco de liquidacao (o fork nao duplica BTC):")
    out["custody"] = {
        "threshold_11_of_21": "captura da mediana = roubo de custodia; "
                              "saida vale zero",
        "threshold_above_11": "cartel nao rouba, mas pode travar "
                              "(liveness) e cobrar resgate ate o "
                              "desconto que o preso aceita",
        "unilateral_redemption": "resgate objetivo sem mediana "
                                 "(script/cofre do usuario) e a unica "
                                 "saida que nao pede permissao ao "
                                 "capturado",
        "settlement_price": "congelar no ultimo print da mediana "
                            "(reference CDP protocol) e envenenavel pela captura; "
                            "preco de saida tem de ser objetivo "
                            "(colateral/oferta, TWAP pre-gatilho ou "
                            "minimo dos dois)"}
    for k, v in out["custody"].items():
        print(f" {k}: {v}")
    print(" pro-rata sem corrida (reference CDP protocol: mesma fracao p/ quem chega "
          "cedo ou tarde) mata o incentivo de corrida; sem isso, "
          "saida vira bank run e o ultimo paga.")

    print("\nveredito: saida defende o usuario (teto de perda ~ e + "
          "janela), mas so dissuade o plantador se (a) resgate "
          "unilateral objetivo alcanca o BTC sem a mediana, (b) "
          "saida em massa objetiva poe o stake em risco, e (c) o "
          "preco de liquidacao nao e o ultimo print capturado. "
          "Fork de ledger sem custodia e teatro: duplica o livro, "
          "nao o lastro.")
    out["verdict"] = ("exit caps user loss; deters planter only with "
                      "unilateral objective redemption + mass-exit "
                      "stake forfeit + non-median settlement price")
    path = (Path(__file__).resolve().parents[1] / "state" /
            "simulator_state" / "alarm_exit_fork_2026-12-16.json")
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"\nsalvo: {path.name}")


if __name__ == "__main__":
    main()
