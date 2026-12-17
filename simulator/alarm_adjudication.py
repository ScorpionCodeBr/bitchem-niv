"""BitChem alarm layer, option (a) adjudication (project-owner decision
2026-12-15 23:10 -03; form closed 23:13 in alarm_external_proof.py).

Question: who judges the external proof, and can the accusation channel
itself be turned into extortion / griefing / judge capture without
closing the door on the true whistleblower?

Setup inherited from 23:13: cap k=7 of M=21, pure median, persistent
identity + collective slash S per linked identity (S=5.12 at scenario
q_ext=0.1; S=2.05 if whistleblower bounty b=0.25 makes silence cost
the whole gain). Accused group size k_a (11 = worst measured gain).
Slashed pool P = k_a*S; accuser bounty b*P if upheld.

Declared scenario variables (never measured facts):
  f = P(false accusation is upheld)   -- judge error / capture rate
  q = P(true accusation is upheld)    -- documentary proof strength
  C = accuser bond, lost if accusation is rejected, returned if upheld
  D = defence cost imposed on each accused even when acquitted
      (time, stake locked during challenge, reputation)
  V = extra gain to a rival accuser if honest competitors are expelled

Three attacks, each gives a floor for C; the true whistleblower gives
a ceiling. A finite bond works iff floor < ceiling.

  1. False filing for the bounty: EV = f*b*P - (1-f)*C <= 0
        => C >= f*b*P/(1-f)
  2. Extortion (threaten m honest victims, extract up to their
     expected loss f*S + D each; threat is credible only if filing
     is not ruinous, so deterring filing also caps extortion, but
     we size C against the extraction directly, the harder test
     when D > 0): C >= (m*(f*S + D) - f*b*P) / (1-f)  [net of the
     filing payoff the extortionist gives up by settling]
     Simplified reported bound: C >= m*(f*S + D)/(1-f).
  3. Griefing: impose D on m accused at cost (1-f)*C (bond lost on
     rejection; if a share of the lost bond compensates the accused,
     griefing is a transfer, not a profit, once C >= m*D).
        => C >= m*D  (full compensation rule)
  Rival elimination adds V to the false-filing gain:
        => C >= f*(b*P + V)/(1-f)

  True whistleblower participation: EV = q*b*P - (1-q)*C - cost >= 0
        => C <= (q*b*P - cost)/(1-q)

Judge capture: bribing a jury of n (majority n//2+1) drawn AFTER the
accusation. Each juror demands at least p_det*J (expected loss of
juror stake J if the bribe is detected / they end in the slashed
minority). Attacker budget = gain from a false conviction = b*P + V.
Capture is uneconomic iff majority * p_det * J > b*P + V.
Tier-1 self-authenticating proof (reused signing/withdrawal key,
signed false declaration contradicted by a signed document) needs no
discretionary judge at all: f -> 0 by verification, C is anti-spam.
Only tier-2 documentary proof goes to a jury.
"""
import json
from pathlib import Path

B = 0.25          # whistleblower bounty share (23:13)
K_A = 11          # accused group size, worst measured gain
S_CASES = {"S=5.12 (q_ext=0.1)": 5.12, "S=2.05 (bounty)": 2.05}


def c_floor_filing(f, P, V=0.0):
    return f * (B * P + V) / (1 - f)


def c_floor_extortion(f, S, m, D):
    return m * (f * S + D) / (1 - f)


def c_ceiling(q, P, cost=0.0):
    return (q * B * P - cost) / (1 - q)


def main():
    out = {"b": B, "k_accused": K_A, "cases": {}}
    for label, S in S_CASES.items():
        P = K_A * S
        print(f"\n== {label}: pool P={P:.2f}, bounty b*P={B*P:.2f} ==")
        case = {"S": S, "pool": round(P, 2), "bounty": round(B * P, 2)}
        print(" C floor, false filing for bounty (V=0 / V=7 rival gain):")
        case["floor_filing"] = {}
        for f in (0.001, 0.01, 0.05, 0.1, 0.25, 0.5):
            c0, c7 = c_floor_filing(f, P), c_floor_filing(f, P, V=7.0)
            case["floor_filing"][str(f)] = {"V0": round(c0, 3), "V7": round(c7, 3)}
            print(f"  f={f:<6} C>={c0:7.3f}   (V=7: {c7:7.3f})")
        print(" C floor, extortion of m=11 honest, D=0 / D=0.05 each:")
        case["floor_extortion"] = {}
        for f in (0.01, 0.05, 0.1, 0.25):
            c0 = c_floor_extortion(f, S, K_A, 0.0)
            cd = c_floor_extortion(f, S, K_A, 0.05)
            case["floor_extortion"][str(f)] = {"D0": round(c0, 3), "D0.05": round(cd, 3)}
            print(f"  f={f:<6} C>={c0:7.3f}   (D=0.05: {cd:7.3f})")
        print(f" C floor, griefing compensation m*D (D=0.05): {K_A*0.05:.2f}")
        case["floor_griefing_D0.05"] = round(K_A * 0.05, 3)
        print(" C ceiling, true whistleblower (cost=0 / cost=1):")
        case["ceiling_whistle"] = {}
        for q in (0.5, 0.8, 0.95):
            c0, c1 = c_ceiling(q, P), c_ceiling(q, P, cost=1.0)
            case["ceiling_whistle"][str(q)] = {"cost0": round(c0, 2), "cost1": round(c1, 2)}
            print(f"  q={q:<6} C<={c0:7.2f}   (cost=1: {c1:7.2f})")
        # Window check: worst floor (extortion D=0.05, f) vs ceiling (q, cost=1)
        print(" Window [floor_extortion(D=0.05), ceiling(cost=1)]:")
        case["window"] = {}
        for f in (0.01, 0.05, 0.1, 0.25):
            lo = c_floor_extortion(f, S, K_A, 0.05)
            for q in (0.5, 0.8):
                hi = c_ceiling(q, P, cost=1.0)
                case["window"][f"f={f},q={q}"] = {
                    "lo": round(lo, 2), "hi": round(hi, 2), "open": lo < hi}
                print(f"  f={f:<6} q={q}: [{lo:.2f}, {hi:.2f}] "
                      f"{'ABERTA' if lo < hi else 'FECHADA'}")
        # f at which window closes (extortion floor = ceiling, q=0.8):
        # m*(f*S+D)/(1-f) = hi  ->  f = (hi - m*D)/(m*S + hi)
        hi = c_ceiling(0.8, P, cost=1.0)
        f_star = (hi - K_A * 0.05) / (K_A * S + hi)
        case["f_star_window_closes_q0.8"] = round(f_star, 3)
        print(f" f* que fecha a janela (q=0.8, D=0.05): {f_star:.3f}")
        # Jury capture: majority * p_det * J > b*P + V
        print(" Jury capture: J minimo por jurado (n=7, maioria 4):")
        case["jury_J_min"] = {}
        for V in (0.0, 7.0):
            for p_det in (0.1, 0.5, 1.0):
                J = (B * P + V) / (4 * p_det)
                case["jury_J_min"][f"V={V},p_det={p_det}"] = round(J, 2)
                print(f"  V={V} p_det={p_det}: J>={J:.2f} "
                      f"({J/S:.2f}x S por jurado)")
        out["cases"][label] = case
    state = (Path(__file__).resolve().parents[1] / "state"
             / "simulator_state" / "alarm_adjudication_2026-12-15.json")
    state.write_text(json.dumps(out, indent=1))
    print("\nsaved", state.name)


if __name__ == "__main__":
    main()
