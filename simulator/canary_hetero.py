"""BitChem rodada 2026-12-15 04:43 -03: deriva heterogenea do canario.

Proximo passo de 04:13: choque exogeno entre linha de base e degraus
que NAO e comum a todos os tipos. A deriva comum cancela no DiD e no
diferencial por construcao; a heterogenea pode imitar dano da taxa.
Mesma regua de 04:13 (4 mundos x v pos/neg x bases giro/estoque/saida,
bilateral p10, grade grossa, k=5, sigma_obs=1 p.p., sonda/selecao
fixas, viavel = raiz no teto e perda de giro <=5 p.p., inviavel 0,
40 replicacoes, semente pareada entre cenarios).

Cenarios de deriva (hipotese declarada; todos com media simples
-4 p.p. entre os 4 tipos, para comparar com a deriva comum -4):
- sem_deriva: vetor zero;
- comum-4: -4 em todos (referencia de 04:13);
- marginal-16: -16 so no tipo de menor v (o marginal ex ante:
  tipo 0 se v positivo, tipo 3 se v negativo), 0 nos demais;
- inv_v: proporcional a 1/v, normalizado para media -4 (quem
  valoriza menos a rede sente mais o choque de clima).
A deriva entra SO nas observacoes dos degraus (agregada = media
ponderada por estoque dos vetores; por tipo = vetor), depois da
linha de base e da selecao de braco. Nao muda ganho nem viabilidade
verdadeiros: e choque de medicao/clima, nao da taxa.

Regras: dupla_max8 (pico ou canario>8), dupla_dif6 (pico ou
diferencial>6), dif6_solo, dupla_did8_agg (testemunha agregada de
04:13: um numero de deriva para todos), dupla_did8_tipo (testemunha
observada POR TIPO, k=5 por tipo: ajusta cada queda pelo seu tipo e
o pico pela deriva agregada estimada da testemunha; custo declarado:
4x observacao da testemunha), ex_post_bilateral (teto).
Criterio pre-registrado (04:13): a rotacao v positivo/giro sobrevive
perto do ex post sem perder o caso caro (original v negativo/estoque).
"""
import json, random, statistics
from pathlib import Path
from auction_heterogeneity import BUDGET, TYPES, V_NEG, V_POS
from bilateral_probe import choose_arm
from concentration_composite import WORLDS, composite
from coverage_floor import alloc_cov
from dual_guard import step_data2
from level_guard import B_REF, HONEST, K_OBS, REPS, SIGMA, probe_order
from peak_fine import COARSE, P
from tax_bases import metrics

BASE = Path(__file__).resolve().parents[1]
OUT = BASE/"state"/"simulator_state"/"canary_hetero_2026-12-15.json"
SCEN = ("sem_deriva","comum-4","marginal-16","inv_v")
RULES = ("dupla_max8","dupla_dif6","dif6_solo","dupla_did8_agg",
         "dupla_did8_tipo","ex_post_bilateral")

def drift_vec(sc, vs):
    if sc=="sem_deriva": return [0.0]*4
    if sc=="comum-4": return [-4.0]*4
    if sc=="marginal-16":
        m=min(range(4), key=lambda i: vs[i]); v=[0.0]*4; v[m]=-16.0; return v
    w=[1.0/x for x in vs]; tot=sum(w)
    return [-16.0*x/tot for x in w]  # media -4

def apply_guard(steps, base_ret, base_tipo, first, rule):
    peak=base_ret; prev=(0.0,0.0,True)
    for st in steps:
        if rule=="ex_post_bilateral": continue
        if st["sem_raiz"]: return prev
        quedas=[base_tipo[i]-st["obs_tipo"][i] for i in range(4)]
        nf=[quedas[i] for i in range(4) if i!=first]
        can=max(nf); dif=can-statistics.mean(nf)
        pico=st["obs"]<peak-0.5
        d_agg=st["obs_controle"]-base_ret
        # testemunha por tipo: deriva estimada de cada tipo
        d_tipo=[st["obs_controle_tipo"][i]-base_tipo[i] for i in range(4)]
        can_tipo=max(quedas[i]+d_tipo[i] for i in range(4) if i!=first)
        d_agg_tipo=sum(TYPES[i][0]*d_tipo[i] for i in range(4))
        trig={"dupla_max8": pico or can>8,
              "dupla_dif6": pico or dif>6,
              "dif6_solo": dif>6,
              "dupla_did8_agg": (st["obs"]-d_agg<peak-0.5) or can+d_agg>8,
              "dupla_did8_tipo": (st["obs"]-d_agg_tipo<peak-0.5) or can_tipo>8}[rule]
        if trig: return prev
        adj={"dupla_did8_agg":st["obs"]-d_agg,
             "dupla_did8_tipo":st["obs"]-d_agg_tipo}.get(rule, st["obs"])
        peak=max(peak,adj); prev=(st["ganho"],st["B"],st["viavel"])
    if rule=="ex_post_bilateral":
        b=max(steps,key=lambda s:s["ganho"]); return b["ganho"],b["B"],b["viavel"]
    return prev

def main():
    state=json.loads((BASE/"state"/"simulator_state"/"nanocosm_forward.json").read_text())
    res={"nanocosmo_rounds":state["rounds"],"orcamento_pct":round(BUDGET,4),
         "grade_B":COARSE,"k_obs":K_OBS,"reps":REPS,"mundos":{}}
    totals={sc:{r:[] for r in RULES} for sc in SCEN}
    infeas={sc:{r:[] for r in RULES} for sc in SCEN}
    for nome,(true_a,sig_a) in WORLDS.items():
        s0,_,_=alloc_cov(composite(sig_a),true_a,sig_a,0.20,0.0)
        entry={"alfa_verdadeiro":true_a,"alfa_sinal":sig_a}
        for v_nome,vs in (("pos",V_POS),("neg",V_NEG)):
            ref0=metrics("giro",s0,true_a,vs,0.0)
            entry[v_nome]={"ref_B0":ref0,"bases":{}}
            for base in HONEST:
                cache={}; arm_cache={}; bentry={}
                for sc in SCEN:
                    dv=drift_vec(sc,vs)
                    d_agg_true=sum(TYPES[i][0]*dv[i] for i in range(4))
                    rng=random.Random(hash((nome,v_nome,base,P,"canario-hetero"))&0xFFFFFFFF)
                    per={r:{"g":[],"inv":0} for r in RULES}
                    for _ in range(REPS):
                        def obs(x): return statistics.mean(x+rng.gauss(0,1.0) for _ in range(K_OBS))
                        base_ret=obs(ref0["ret_necessidade_pct"])
                        base_tipo=[obs(x) for x in ref0["retencao_por_tipo_pct"]]
                        ordem=probe_order(P,true_a,vs,rng)
                        arms=[ordem,list(reversed(ordem))]
                        order=arms[choose_arm(arm_cache,base,true_a,vs,arms,ref0,rng)]
                        steps=[]
                        for b in COARSE:
                            d=dict(step_data2(cache,base,true_a,vs,order,b,ref0))
                            if not d["sem_raiz"]:
                                d["obs"]=obs(d["ret_true"]+d_agg_true)
                                d["obs_tipo"]=[obs(d["ret_tipo_true"][i]+dv[i]) for i in range(4)]
                                d["obs_controle"]=obs(ref0["ret_necessidade_pct"]+d_agg_true)
                                d["obs_controle_tipo"]=[obs(ref0["retencao_por_tipo_pct"][i]+dv[i]) for i in range(4)]
                            steps.append(d)
                        for rule in RULES:
                            g,bp,feas=apply_guard(steps,base_ret,base_tipo,order[0],rule)
                            per[rule]["g"].append(g)
                            if bp>0 and not feas: per[rule]["inv"]+=1
                    sentry={}
                    for rule in RULES:
                        gs=per[rule]["g"]; totals[sc][rule].append(statistics.mean(gs))
                        infeas[sc][rule].append(per[rule]["inv"]/REPS)
                        sentry[rule]={"ganho_medio_pp":round(statistics.mean(gs),2),
                                      "frac_inviavel":round(per[rule]["inv"]/REPS,2)}
                    bentry[sc]=sentry
                    print(nome,v_nome,base,sc,{r:sentry[r]["ganho_medio_pp"] for r in RULES})
                entry[v_nome]["bases"][base]=bentry
        res["mundos"][nome]=entry
    res["resumo_24"]={sc:{r:{"soma":round(sum(totals[sc][r]),1),
        "frac_inviavel_media":round(statistics.mean(infeas[sc][r]),3)} for r in RULES} for sc in SCEN}
    res["nota"]="Deriva heterogenea media -4 p.p.; testemunha agregada x por tipo; inviavel 0; sorteio novo."
    OUT.write_text(json.dumps(res,indent=2,ensure_ascii=False))
    print(json.dumps(res["resumo_24"],indent=2)); print("saved",OUT)

if __name__=="__main__": main()
