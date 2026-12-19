"""BitChem alarm layer, option (a): self-authenticating fraction of
external proof (named next attack 2026-12-16 01:13, after operator
revenue).

Inherited form: M=21 median operators, cap k=7, persistent identity +
collective slash on external proof of common control, S=5.12 sized at
scenario q_ext=0.1, deductible X=S with S'=5.59 (00:13), accuser bond
C~S, defence appeal jury N=45 supermajority 2/3, J=S (00:43), operator
cost 0.102/horizon base (01:13). Gain of k=11 vs cap = 5.63/horizon
(measured 22:13 grid). Net slash pool at k=11: 11*S' - X = 56.37, so
deterrence needs q_ext >= 5.63/56.37 = 0.0999 -- the 0.1 scenario by
construction.

Question: how much of the external proof can be self-authenticating
(verifiable without a jury: same key signing for two identities,
signed admission, leaked signed instruction) versus documentary
(nominee testimony, e-mail/IP records, funding-source heuristics --
jury-capturable with budget P), and how do f, q_ext and operator cost
move with that fraction alpha?

Central correction this round: alpha is NOT a protocol parameter.
Evidence taxonomy for common control:
  1. Cryptographic: proves KEY SHARING, not common personhood. It only
     bites if the protocol makes key sharing itself a strict-liability
     slashable offence -- and then a disciplined controller simply
     uses distinct keys, distinct funding, distinct machines: alpha
     is chosen by the attacker, at a discipline cost c_d per extra
     identity per horizon. Observed proof cases are the sloppy
     attackers (selection); the binding alpha is the minimum over
     attacker strategies, not the average over caught cases.
  2. On-chain linkage (common funding source, consolidation): data is
     publicly verifiable but the inference is heuristic -- false
     positives from exchange omnibus wallets / CoinJoin / PayJoin,
     and the attacker buys separation at some c_d.
  3. Documentary/off-chain: jury territory (f, capture budget P).

Model: per horizon a proof event emerges with probability e (leak,
whistleblower, mistake). Conditional on emergence, fraction alpha is
self-authenticating (upheld w.p. ~1, false-positive ~0 -- signatures
cannot be forged) and 1-alpha documentary (upheld w.p. u; u -> 0 if
the guilty group captures the appeal with budget P at low p_det,
00:43). So q_ext = e * (alpha + (1-alpha)*u), and the emergence rate
needed for deterrence is e_req = 0.0999 / (alpha + (1-alpha)*u).
False proof is asymmetric: a false accuser cannot forge a signature,
so false cases are documentary by necessity -- accepting documentary
proof keeps f at its documentary level no matter how high alpha is
for true cases; rejecting documentary proof (self-auth only) sends
f -> 0 but lets the disciplined attacker set alpha -> 0 and q_ext
with it. There is no alpha the protocol can simply pick.

Policy variables actually available:
  beta  slash weight for documentary proof (partial slash): scales
        deterrence, false-proof cost AND jury capture budgets
        (b*beta*P false conviction, beta*P guilty reversal) all
        linearly -- no free lunch per unit of deterrence, except
        fixed points: accuser bounty b*beta*P falls below the
        accuser bond C at beta < C/(b*P) = 0.364, and the jury fee
        does not scale down.
  c_d   discipline cost forced on the attacker: simultaneous
        distinct challenges / unique-personhood presence / hired
        nominees. Deterrence = q_ext*pool + (k-cap)*c_d. If the
        documentary channel is captured (u=0) and alpha=0, deterrence
        is 4*c_d alone, needing c_d >= 5.63/4 = 1.41 per extra
        identity per horizon -- compare honest operator cost
        0.102/horizon (01:13) and honest net per member -0.105 at
        the cap (22:13): the nominee wage that saves the design is
        ~14x what an honest operator costs, in a system where honest
        operation itself is currently loss-making in the model.
        Nominees also re-open the whistleblower race (b*P bounty):
        silence premium adds to c_d, which helps deterrence but is
        paid by the controller only while b*P stays credible.

Declared scenario variables, never measured facts: e, alpha, u, f,
c_d, beta. Hypothesis, not forward evidence; marco zero intact.
"""
import json
from pathlib import Path

M, CAP, K_BIND = 21, 7, 11
S, X, S_DED = 5.12, 5.12, 5.59
POOL_NET = K_BIND * S_DED - X          # 56.37
GAIN11 = 5.63
Q_REQ = GAIN11 / POOL_NET              # ~0.0999
B = 0.25
C_BOND = S
HONEST_COST = 0.102                    # base, 01:13
HONEST_NET_CAP = -0.105                # per member at k=7, 22:13
F_DOC = 0.05                           # documentary false-proof scenario


def e_required(alpha, u):
    denom = alpha + (1 - alpha) * u
    return None if denom <= 0 else Q_REQ / denom


def main():
    out = {"pool_net": round(POOL_NET, 2), "q_req": round(Q_REQ, 4),
           "e_required": {}, "beta": {}, "discipline": {}}
    print(f"pool liquido k=11: {POOL_NET:.2f}; q_ext necessario: {Q_REQ:.4f}")
    print("\ne necessario (emergencia de prova/horizonte) por alpha x u:")
    for u in (0.0, 0.25, 0.5, 0.9):
        row = {}
        for alpha in (0.0, 0.1, 0.25, 0.5, 0.75, 1.0):
            e = e_required(alpha, u)
            row[f"alpha={alpha}"] = None if e is None else round(e, 3)
        out["e_required"][f"u={u}"] = row
        print(f" u={u}: " + " ".join(
            f"a={a}:{('inf' if v is None else format(v, '.3f'))}"
            for a, v in zip((0, .1, .25, .5, .75, 1), row.values(), strict=True)))

    # Documentary partial slash beta: linear scaling + fixed points.
    print("\nbeta (peso do corte documental):")
    for beta in (0.1, 0.25, 0.364, 0.5, 1.0):
        # e needed if alpha=0, u=0.5, slash scaled by beta
        e = Q_REQ / (beta * 0.5)
        false_cost = F_DOC * beta * max(0.0, S_DED - X / 1)
        bounty = B * beta * POOL_NET
        # guilty-reversal capture threshold, N=45 supermajority m2=30, J=S
        p_star = beta * POOL_NET / (30 * S)
        out["beta"][str(beta)] = {
            "e_req_alpha0_u0.5": round(e, 3),
            "false_cost_nh1": round(false_cost, 4),
            "bounty": round(bounty, 2), "bounty_vs_bond_C": round(bounty / C_BOND, 2),
            "p_star_guilty_reversal": round(p_star, 3)}
        print(f" beta={beta}: e_req(a=0,u=.5)={e:.3f} custo_falso={false_cost:.4f} "
              f"recompensa={bounty:.2f} ({bounty/C_BOND:.2f}x caucao C) "
              f"p*_reversao_culpado={p_star:.3f}")
    print(f" recompensa < caucao C quando beta < {C_BOND/(B*POOL_NET):.3f}")

    # Discipline cost c_d forced on attacker (nominees / simultaneity).
    print("\nc_d (custo de disciplina por identidade extra/horizonte):")
    for q_doc in (0.0, 0.025, 0.05, 0.0999):
        need = max(0.0, (GAIN11 - q_doc * POOL_NET) / (K_BIND - CAP))
        out["discipline"][f"q_ext={q_doc}"] = {
            "c_d_required": round(need, 3),
            "x_honest_cost": round(need / HONEST_COST, 1) if need else 0}
        print(f" q_ext={q_doc}: c_d>={need:.3f} "
              f"({need/HONEST_COST:.1f}x custo honesto {HONEST_COST})")
    print(f" ganho por identidade extra: {GAIN11/(K_BIND-CAP):.3f}/horizonte; "
          f"liquido honesto no teto: {HONEST_NET_CAP}/membro")

    # Honest cost under policies: self-auth only vs documentary accepted.
    carry_jury = HONEST_COST - F_DOC * (S_DED - X)   # remove false-proof term
    out["honest_cost"] = {
        "documentary_accepted_nh1": HONEST_COST,
        "self_auth_only_f_to_0": round(carry_jury, 4),
        "note": "self-auth-only saves the false-proof term but alpha->0 "
                "for disciplined attacker, q_ext collapses unless c_d forced"}
    print(f"\ncusto honesto: documental aceita={HONEST_COST} "
          f"so-autoautenticavel(f->0)={carry_jury:.4f} "
          f"(economia de {F_DOC*(S_DED-X):.4f}, ao preco de q_ext)")

    dest = (Path(__file__).resolve().parents[1] / "state"
            / "simulator_state" / "alarm_self_authenticating_2026-12-16.json")
    dest.write_text(json.dumps(out, indent=2))
    print(f"\nsalvo em {dest.name}")


if __name__ == "__main__":
    main()
