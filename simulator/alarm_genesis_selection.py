"""BitChem alarm layer, option (a): genesis selection of the 21
(named next attack 2026-12-16 03:13, after bootstrap subsidy).

Inherited form: M=21 median operators, cap k=7, S'=5.59, honest
cost 0.102/operator/horizon (revenue covers it, net seat value
~0), collusion gain at k=11 = 5.63/horizon (0.512/seat/horizon).
Slash requires EXTERNAL PROOF OF COMMON CONTROL of false
identities. Key distinction this round: 11 distinct real persons
who are merely LOYAL (a cartel) are not false identities; no
proof of common control exists against them, q_ext ~ 0 for
loyalty. Genesis selection is therefore the only line against a
planted cartel, and every selection rule must be priced by what
it costs to plant 11 loyal seats vs the 5.63/horizon they earn.

Declared model (hypothesis, not forward evidence):
 - stake S' is REFUNDABLE (locked, slashable only on proof), so
   capital locked != cost; sunk cost per seat/horizon is carry
   (in the 0.102) + identity cost + q_ext*S'.
 - honest seat net value ~0 (revenue = cost); colluder seat
   value = 0.512/horizon. Any allocation by willingness to pay
   or lock therefore adversely selects colluders.
 - lottery (sortition) is only as clean as its candidate pool;
   flooding the pool with loyal candidates is hypergeometric.
 - the founder is an insider with advance knowledge: aging /
   proof-of-time defences can be pre-computed by him, and a
   verifiable draw he dislikes can be aborted and re-launched
   (abort = reroll) unless launch is committed in advance.

Real anchor fetched this round (2026-12-16): Steem, March 2020.
Stake-weighted witness election; the founder-side stake
(Steemit Inc., ~1/5 of supply, long pledged not to vote) plus
exchange customer funds replaced 20 of 21 witnesses within
~44 minutes. The community's remedy was not a rule inside the
system but exit: the Hive fork (20 March 2020),
excluding the founder stake. Genesis allocation of
governance power, once sold/transferred, was not recoverable
in-protocol.
"""
import json, math
from math import comb
from pathlib import Path

M, MAJ, S_DED = 21, 11, 5.59
COST_OP, GAIN = 0.102, 5.63
SEAT_GAIN = GAIN / MAJ          # 0.512 / seat / horizon
P = 56.37


def hypergeom_tail(N, L, n=M, need=MAJ):
    """P(>=need loyal in n drawn without replacement from N, L loyal)."""
    tot = comb(N, n)
    return sum(comb(L, x) * comb(N - L, n - x)
               for x in range(need, min(L, n) + 1)
               if 0 <= n - x <= N - L) / tot


def main():
    out = {}
    print(f"ganho/cadeira/horizonte={SEAT_GAIN:.3f}; custo honesto="
          f"{COST_OP} (receita cobre, valor liquido da cadeira ~0)\n")

    print("1) fundador escolhe / 11 leais distintos (cartel, sem "
          "identidade falsa):")
    cap = MAJ * S_DED
    out["founder_picks"] = {
        "capital_locked": round(cap, 2),
        "carry_per_horizon_11": round(MAJ * COST_OP, 3),
        "gain_per_horizon": GAIN,
        "net_per_horizon": round(GAIN - MAJ * COST_OP, 3),
        "payback_horizons_if_stake_burned": round(cap / GAIN, 1),
        "return_on_locked_per_horizon": round(GAIN / cap, 4)}
    print(f" capital travado 11xS'={cap:.2f} (reembolsavel); carrego "
          f"{MAJ*COST_OP:.3f}/horizonte vs ganho {GAIN}: liquido "
          f"+{GAIN-MAJ*COST_OP:.2f}/horizonte; mesmo se o stake fosse "
          f"QUEIMADO, payback em {cap/GAIN:.1f} horizontes; retorno "
          f"{100*GAIN/cap:.1f}%/horizonte sobre o travado. q_ext~0: "
          f"lealdade nao e identidade falsa, nao ha prova a apresentar.")

    print("\n2) sorteio verificavel entre candidatos com stake "
          "(inundar o pool):")
    out["lottery_flood"] = {}
    for N in (42, 63, 105, 210):
        row = {}
        for target in (0.5, 0.9, 0.99):
            L = next(L for L in range(MAJ, N + 1)
                     if hypergeom_tail(N, L) >= target)
            row[f"p>={target}"] = {"loyal_candidates": L,
                                   "share": round(L / N, 3),
                                   "capital_locked": round(L * S_DED, 1)}
            print(f" N={N:3d} candidatos, P(>=11 leais)>={target}: "
                  f"L={L} ({100*L/N:.0f}% do pool), capital travado "
                  f"{L*S_DED:.0f} (reembolsavel aos perdedores)")
        out["lottery_flood"][f"N={N}"] = row
    print(" custo afundado do sorteio = carrego durante a candidatura "
          "+ custo de identidade por candidato; o stake volta. Sem "
          "admissao cara ao pool, sorteio so troca 'escolher 11' por "
          "'registrar ~metade do pool'. Pool honesto e endogeno: "
          "cadeira vale ~0 p/ honesto, 0,512/horizonte p/ conluiador "
          "-- quem se candidata de graca sao ideologos, leais e "
          "conluiadores (selecao adversa na composicao do pool).")

    print("\n3) leilao de stake / top-21 por stake:")
    out["auction"] = {}
    for T in (10, 30, 100):
        pv_seat = SEAT_GAIN * T     # undiscounted ceiling, declared
        out["auction"][f"T={T}"] = {
            "colluder_max_burned_bid_per_seat": round(pv_seat, 2),
            "honest_max_bid": 0.0,
            "cost_11_seats_burned": round(MAJ * pv_seat, 1)}
        print(f" mandato T={T}: conluiador paga ate {pv_seat:.2f}/"
              f"cadeira queimado (11 cadeiras: {MAJ*pv_seat:.0f}); "
              f"honesto paga ~0. Leilao com lance queimado seleciona "
              f"conluiador por construcao; com stake reembolsavel, "
              f"seleciona riqueza e o custo afundado volta a ser so "
              f"o carrego. Riqueza vira mediana nos dois casos.")

    print("\n4) rotacao programada (troca 1/3 a cada T horizontes, "
          "reposicao honesta):")
    out["rotation"] = {}
    loyal = float(MAJ)
    for step in range(1, 7):
        loyal *= 2 / 3
        out["rotation"][f"after_{step}_rotations"] = round(loyal, 2)
        print(f" apos {step} rotacao(oes): leais esperados {loyal:.2f}"
              f"{'  <- maioria perdida' if loyal < MAJ and step == 1 else ''}")
    print(" rotacao mata a maioria plantada na 1a troca SE a reposicao "
          "for honesta -- mas cada rotacao e um novo evento de selecao "
          "inundavel, e o fundador pode plantar de novo a cada uma. "
          "Rotacao limita o valor do mandato (T x 5,63), nao fecha a "
          "porta; e cobra continuidade/competencia dos honestos.")

    print("\n5) canais divididos (nenhum seletor monta maioria): "
          "7 fundador + 7 sorteio + 7 stake, teto por canal = k=7")
    # founder channel gives 7 loyal; need >=4 of remaining 14.
    # lottery channel: 7 drawn from pool share s loyal; stake
    # channel assumed captured by wealth/loyal in worst case or
    # honest in best case -- report both bounds.
    out["split_channels"] = {}
    for s in (0.25, 0.5):
        # P(>=4 loyal in 7 lottery draws, binomial approx declared)
        p4 = sum(comb(7, x) * s**x * (1 - s)**(7 - x)
                 for x in range(4, 8))
        out["split_channels"][f"pool_share={s}"] = {
            "p_majority_if_stake_channel_honest": round(p4, 4),
            "p_majority_if_stake_channel_captured": 1.0}
        print(f" pool {100*s:.0f}% leal: P(maioria)={p4:.3f} se o canal "
              f"stake for honesto; =1 se o canal stake for capturado "
              f"(7+7=14). Dividir canais so ajuda se TODOS os canais "
              f"forem limpos; um canal capturado + fundador = maioria.")

    print("\n6) aborto como reroll e envelhecimento pre-computado:")
    out["abort_reroll"] = {}
    for p in (0.5, 0.1, 0.01):
        out["abort_reroll"][f"p={p}"] = {
            "expected_launches_to_favourable_draw": round(1 / p, 1)}
        print(f" P(sorteio favoravel)={p}: lancamentos esperados ate "
              f"um favoravel = {1/p:.0f} se abortar for gratis "
              f"(atraso/reputacao). Sorteio verificavel sem compromisso "
              f"de lancamento e reroll com custo social, nao trava.")
    print(" prova de tempo/envelhecimento de identidade: o fundador "
          "conhece a data de lancamento antes de todos e pre-envelhece "
          "candidatos; a defesa so morde quem chega depois (outsider), "
          "nunca o insider. Ancora externa (mineradores BTC, contas "
          "antigas, KYC) importa plutocracia/autoridade de fora -- o "
          "mesmo preco ja medido p/ c_id-pessoa (02:13).")

    print("\n7) aumentar M na genese:")
    out["bigger_m"] = {}
    for Mx in (21, 31, 45):
        maj = Mx // 2 + 1
        out["bigger_m"][f"M={Mx}"] = {
            "majority": maj,
            "capital_to_plant": round(maj * S_DED, 1),
            "honest_total_cost": round(Mx * COST_OP, 3)}
        print(f" M={Mx}: maioria {maj}, capital p/ plantar "
              f"{maj*S_DED:.0f}, custo honesto total {Mx*COST_OP:.2f}/"
              f"horizonte (deficit de bootstrap sobe junto, 03:13). "
              f"M maior encarece plantar linearmente e encarece o "
              f"honesto na mesma proporcao: nao muda a razao.")

    print("\nleitura: nenhum desenho de selecao fecha a genese "
          "sozinho. Stake reembolsavel nao e custo; cadeira honesta "
          "vale ~0 e cadeira de conluio vale 0,512/horizonte, logo "
          "voluntariado, leilao e inundacao de pool selecionam a "
          "favor do atacante. O que sobrevive e combinacao com teto "
          "por canal <=7 + sorteio com pool admitido por custo real "
          "+ compromisso anti-aborto + rotacao -- e, atras de tudo, a "
          "saida (fork) como remedio final, que foi o que funcionou "
          "no Steem: nao a regra interna, a possibilidade de sair "
          "excluindo o stake do fundador. Quem compraria: o fundador "
          "que quer a mediana compra 11 leais por carrego de "
          "1,12/horizonte contra ganho de 5,63 -- plantar e lucrativo "
          "em qualquer desenho sem custo afundado por cadeira acima "
          "de ~0,512/horizonte de mandato.")
    dest = (Path(__file__).resolve().parents[1] / "state"
            / "simulator_state" / "alarm_genesis_selection_2026-12-16.json")
    dest.write_text(json.dumps(out, indent=2))
    print(f"salvo em {dest.name}")


if __name__ == "__main__":
    main()
