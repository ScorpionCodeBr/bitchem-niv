"""BitChem: sintese unica da camada de alarme que sobrevive.

Marco nomeado em 2026-12-16 21:43: fechar a camada de alarme num objeto
unico (operador opcao (a) do autor do projeto, 2026-12-15 + grade pre-assinada +
custodia limiar + heartbeat + recuperacao separada), com a lista honesta
do que e hipotese declarada vs medido no forward. Nenhum parametro novo:
todas as ancoras sao herdadas das rodadas 2026-12-15/16; esta rodada so
consolida, evita dupla contagem e ordena os riscos residuais.

Regra anti-dupla-contagem: p* = 2,02% (20:43, grade pre-assinada, pi
total declarado 3,5% no crash) JA inclui roubo/captura capados ao bonus
e o grief da custodia limiar de um conjunto (21:13: +0,025pp do segundo
conjunto e o orcamento humano ~+0,03pp de 21:43 sao os unicos acrescimos
fora dele). Custo do operador (demurrage delta, escala Q) e camada
separada, paga pelo detentor via delta, nao somada a p* (unidades e
pagadores diferentes: p* e premio do cunhador no crash; delta e taxa
corrente sobre estoque). Misturar os dois seria numero sem denominador.

Marco zero: nada disto e evidencia forward; fiat so termometro; nenhum
preco de moeda inventado -- p* e delta sao parametros/premios derivados
de ancoras declaradas e de reguas reais citadas nas rodadas de origem.
"""
import json
from pathlib import Path

# Ancoras herdadas (rodada de origem entre parenteses)
P_STAR_GRID = 0.0202        # grade pre-assinada, pi=3,5% crash (20:43)
HUMAN_BUDGET = 0.0003       # orcamento humano com desenho (21:43)
CR, BONUS, GRID_STEP = 1.5, 0.10, 0.02
S_PRIME = 5.59              # stake com franquia X=S (00:13)
Q_MIN_OVER_P = 38.0         # escala minima Q/P p/ delta<=0,1% (02:13)
DELTA_MAX = 0.001           # demurrage teto declarado (01:13)
SHARE_FAIL_10Y = 0.0115     # 3-de-5 com heartbeat anual (21:43)
SHARE_FAIL_10Y_NO_HB = 0.320
COMMON_SHOCK_FAIL = 0.058   # choque comum 5% dos guardioes (21:43)
LENDING_BTC_YR = 0.0031        # regua real: BTC emprestado (21:13)

DESIGN = [
    ("operador", "opcao (a): identidade persistente, stake S'=5,59 cortavel "
     "so por prova externa de controle comum, teto k=7, mediana pura; "
     "franquia X=S por conjunto provado; caucao C~S do acusador; "
     "recompensa b=0,25 ao delator; apelacao 2/3 N=45 so se houver "
     "jurado externo financiado (senao prova autoautenticavel sustenta q)"),
    ("receita_operador", "demurrage delta em BTC proporcional ao stake, "
     "delta<=0,1%/horizonte exige Q>=38xP; abaixo disso deficit de "
     "bootstrap ~2/horizonte declarado, sem subsidio por identidade"),
    ("cunhagem", "cofre auto-custodiado CR=1,5, grade de liquidacao "
     "pre-assinada a frio passo 2% (16 txs, cobertura +36%), saidas fixas, "
     "excedente devolvido ao cunhador; sem nLockTime na grade; "
     "reassinatura a frio 3-6x/ano (eficiencia, nao solvencia)"),
    ("custodia", "dois conjuntos independentes 3-de-5 de guardioes "
     "diversos (jurisdicao/infraestrutura distintas), heartbeat anual "
     "com prova de posse + re-share"),
    ("recuperacao", "endereco de excedente/dead-man em multisig 2-de-3 "
     "separada da chave que assina a grade"),
    ("compromisso_crash", "K_c de cunhagem pre-comprometido no calmo em "
     "escrow irrevogavel (alpha->0), piso+rateio na renovacao pos-crash"),
]

DECLARED_NOT_MEASURED = [
    "pi total 3,5% no crash e sua decomposicao por modo",
    "q_ext (prova externa emerge e e mantida) e f (falsa prova)",
    "probabilidades humanas: perda de share 5%/guardiao/ano, "
    "indisponibilidade no crash u=10%, choque comum 5%",
    "alpha: demanda real pela NIV a premio p* (nenhum comprador hoje)",
    "delta<=0,1% aceito pelo detentor; Q>=38xP atingivel no bootstrap",
]
MEASURED_FORWARD = [
    "nanocosmo forward desde 2026-12-13 (preco real BTC, 300 clientes): "
    "indice NIV, premium, falencias -- mede o desenho de moeda, NAO a "
    "camada de alarme (sem operadores/guardioes reais no nanocosmo)",
]


def main():
    p_total = P_STAR_GRID + HUMAN_BUDGET
    # Sensibilidade: p* se pi dobrar (LGD medio implicito da grade:
    # (p*-base)/pi com base 1,84% do maximalista, 19:43/20:13)
    base = 0.0184
    lgd_implicit = (P_STAR_GRID - base) / 0.035
    sens = {f"pi={pi:.3f}": round(base + pi * lgd_implicit + HUMAN_BUDGET, 4)
            for pi in (0.0175, 0.035, 0.07, 0.14)}
    out = {
        "p_star_total_crash": round(p_total, 4),
        "p_star_sensibilidade_pi": sens,
        "lgd_implicito_grade": round(lgd_implicit, 4),
        "design": dict(DESIGN),
        "declarado_nao_medido": DECLARED_NOT_MEASURED,
        "medido_forward": MEASURED_FORWARD,
        "riscos_residuais_ordenados": [
            f"choque comum dos guardioes: falha {COMMON_SHOCK_FAIL:.1%} "
            "nao cai com mais conjuntos -- diversidade e o unico remedio",
            "alpha/demanda: p*~2,05% no crash so recruta cunhador se "
            "houver detentor pagando; demanda segue hipotese declarada",
            "bootstrap: Q<38xP deixa deficit ~2/horizonte sem fonte "
            "que nao subsidie Sybil",
            f"shares com heartbeat: {SHARE_FAIL_10Y:.2%} em 10 anos "
            f"(sem heartbeat {SHARE_FAIL_10Y_NO_HB:.0%}) -- risco de "
            "manutencao por decadas, coordenador vivo pressuposto",
            "q_ext documental colapsando (alpha->0 do controlador "
            "disciplinado) exige c_d>=1,41/identidade ou juri nao capturado",
        ],
        "veredito": "PASSOU COM RESSALVA no papel: desenho fechado e "
                    "internamente consistente sem dupla contagem; "
                    "nenhum termo da camada de alarme e medido ainda",
    }
    print(f"p* total no crash: {p_total:.2%} "
          f"(grade {P_STAR_GRID:.2%} + humano {HUMAN_BUDGET:.2%})")
    print("sensibilidade a pi:", sens)
    print("LGD implicito da grade:", round(lgd_implicit, 4),
          "vs equity 0,5 sem grade")
    for nome, txt in DESIGN:
        print("-", nome, ":", txt[:90], "...")
    print(out["veredito"])
    dst = (Path(__file__).resolve().parents[1] / "state" /
           "simulator_state" / "alarm_synthesis_2026-12-16.json")
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("salvo:", dst.name)


if __name__ == "__main__":
    main()
