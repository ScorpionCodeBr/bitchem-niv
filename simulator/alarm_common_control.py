"""BitChem rodada 2026-12-15 22:43 -03: q de deteccao de controle comum.

Proximo passo nomeado as 22:13: stake cortavel S~17 so fecha a forma
teto (k=7 ou 8) + mediana pura se existir canal de deteccao de
controle comum com q >= 0,1 por horizonte (480j) e falso corte
honesto <= 0,1% por horizonte. Esta rodada mede o q alcancavel pelo
COMPORTAMENTO no proprio painel, mesma grade pareada (M=21, 480j,
sigma=2, sementes de 20:13-22:13; NPAN=2000 (primeira execucao com 4000 estourou timeout de 280s sob contencao de CPU -- declarado; 42.000 operadores-horizonte honestos ainda resolvem 0,1%)).

Estatisticas por operador (residuo r_i = obs_i - mediana dos pares):
  corr_top8   media das 8 maiores correlacoes de Pearson de r_i com
              pares (assinatura de controle comum: co-movimento);
  low_top8    idem com o indicador de cauda baixa 1[r_i < -4];
  excesso_top8 media dos 8 maiores excessos de co-ocorrencia de cauda
              baixa sobre o produto das marginais;
  media_neg   -media(r_i) e taxa_low = fracao 1[r_i<-4]: CONTROLES
              marginais (detectam fabricacao lenta, nao controle
              comum; corte por eles pune quem parece fabricante,
              inclusive honesto em regime -- medido).
Limiares calibrados no quantil 99,9% do honesto iid E, em separado,
no quantil 99,9% do honesto em regime parcial rho=0,5 (o falso
positivo perigoso: regime correlaciona honestos). q do grupo =
fracao de paineis com >=1, >=3 e >=maioria dos membros sinalizados
(corte de stake exige identificar identidades; maioria e a leitura
principal, >=3 e leitura generosa de gatilho de investigacao).

Cenarios: honesto, regime parcial, conluio lento p=0,125 com
k=9,10,11 fabricando de forma INDEPENDENTE (como em toda a grade:
membros ja nascem decorrelacionados) e k=11 com decorrelacao ativa
(copula gaussiana equicorrelacionada rho=-1/(k-1) nos hits, mesma
marginal p=0,125). Criterio nomeado as 22:13: existe limiar com
q >= 0,1 para o grupo fragmentado E falso corte honesto <= 0,1%
=> stake cortavel fecha a forma; se q << 0,1 ou o regime explodir
o falso positivo, a duvida de admissao vai ao autor do projeto como espera
real, com o material preparado as 22:13.
Hipotese declarada, nao evidencia; marco zero intacto.
"""
import json
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from alarm_combined import M, HP, SG, A
from alarm_common_shock import telegraph
from alarm_adversary_d import residuals_fast
from scipy.special import ndtri

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "alarm_common_control_2026-12-15.json")
NPAN = 2000
LOW = -4.0
SCORES = ("corr_top8", "low_top8", "excesso_top8", "media_neg",
          "taxa_low")
SCEN = ("honesto", "regime_parcial_rho05", "p125_g9", "p125_g10",
        "p125_g11", "p125_g11_decorr")


def pair_corr(x):
    """x (n,M,HP) -> correlacao de Pearson entre pares (n,M,M)."""
    xc = x - x.mean(axis=2, keepdims=True)
    sd = np.sqrt((xc ** 2).sum(axis=2, keepdims=True))
    z = xc / np.maximum(sd, 1e-9)
    return z @ np.transpose(z, (0, 2, 1))


def topk_mean(mat, k=8):
    """Media dos k maiores fora da diagonal, por linha."""
    m = mat.copy()
    idx = np.arange(mat.shape[1])
    m[:, idx, idx] = -np.inf
    part = np.partition(m, -k, axis=2)[:, :, -k:]
    return part.mean(axis=2)


def scenario(name):
    rng = np.random.default_rng(20261215)
    k = 0
    if name.startswith("p125_g"):
        k = int(name.split("_g")[1].split("_")[0])
    fab = list(range(k))
    scores = {s: [] for s in SCORES}
    pair_stats = []
    for start in range(0, NPAN, 1000):
        n = min(1000, NPAN - start)
        bias = rng.standard_normal((n, M, HP), dtype=np.float32) * 2
        eps = rng.standard_normal((n, M, HP), dtype=np.float32)
        if fab:
            if name.endswith("_decorr"):
                e = rng.standard_normal((n, k, HP), dtype=np.float32)
                z = e - e.mean(axis=1, keepdims=True)
                z = z / z.std(axis=1, keepdims=True)
                hit = z < ndtri(0.125)
            else:
                hit = rng.random((n, k, HP)) < 0.125
            u = np.clip(rng.random((n, k, HP), dtype=np.float32),
                        1e-6, 1 - 1e-6)
            mn = (2 * ndtri(1 - (1 - u) ** (1 / 20))).astype(np.float32)
            for j, op in enumerate(fab):
                bias[:, op] = np.where(hit[:, j], mn[:, j], bias[:, op])
        if name == "regime_parcial_rho05":
            rho = 0.5
            sc = telegraph(rng, (n, 1, HP))
            si = telegraph(rng, (n, M, HP))
            bias = bias + (A * (np.sqrt(rho) * sc
                                + np.sqrt(1 - rho) * si)).astype(np.float32)
        r = residuals_fast(bias + SG * eps)
        low = (r < LOW).astype(np.float32)
        corr = pair_corr(r)
        corr_low = pair_corr(low)
        marg = low.mean(axis=2, keepdims=True)
        co = (low @ np.transpose(low, (0, 2, 1))) / HP
        excesso = co - marg @ np.transpose(marg, (0, 2, 1))
        scores["corr_top8"].append(topk_mean(corr))
        scores["low_top8"].append(topk_mean(corr_low))
        scores["excesso_top8"].append(topk_mean(excesso))
        scores["media_neg"].append(-r.mean(axis=2))
        scores["taxa_low"].append(low.mean(axis=2))
        if fab:
            iu = np.triu_indices(k, 1)
            ih = np.triu_indices(M - k, 1)
            pair_stats.append((
                corr[:, :k, :k][:, iu[0], iu[1]].mean(),
                corr[:, k:, k:][:, ih[0], ih[1]].mean(),
                corr[:, :k, k:].mean(),
                corr_low[:, :k, :k][:, iu[0], iu[1]].mean(),
                corr_low[:, k:, k:][:, ih[0], ih[1]].mean()))
        else:
            iu = np.triu_indices(M, 1)
            pair_stats.append((
                corr[:, iu[0], iu[1]].mean(), np.nan, np.nan,
                corr_low[:, iu[0], iu[1]].mean(), np.nan))
    out = {s: np.concatenate(v, axis=0) for s, v in scores.items()}
    arr = np.array(pair_stats, dtype=float)
    ps = np.array([np.nanmean(arr[:, j]) if not np.all(np.isnan(arr[:, j])) else np.nan for j in range(arr.shape[1])])
    return k, out, ps


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    with Pool(4) as pool:
        data = dict(zip(SCEN, pool.map(scenario, SCEN), strict=True))
    res = {"nanocosmo_rounds": state["rounds"], "paineis": NPAN,
           "M": M, "horizonte_janelas": HP, "sigma": SG,
           "limiar_cauda_baixa": LOW,
           "corr_media_pares": {}, "limiares_q999": {},
           "resultados": {}}
    for nm in SCEN:
        k, _, ps = data[nm]
        res["corr_media_pares"][nm] = {
            "residuo_dentro_grupo_ou_todos": round(float(ps[0]), 4),
            "residuo_honesto_honesto": (None if np.isnan(ps[1])
                                        else round(float(ps[1]), 4)),
            "residuo_grupo_honesto": (None if np.isnan(ps[2])
                                      else round(float(ps[2]), 4)),
            "cauda_dentro_grupo_ou_todos": round(float(ps[3]), 4),
            "cauda_honesto_honesto": (None if np.isnan(ps[4])
                                      else round(float(ps[4]), 4))}
    for calib in ("honesto", "regime_parcial_rho05"):
        res["limiares_q999"][calib] = {
            s: round(float(np.quantile(data[calib][1][s], 0.999)), 4)
            for s in SCORES}
    for calib in ("honesto", "regime_parcial_rho05"):
        entry = {}
        for s in SCORES:
            thr = np.quantile(data[calib][1][s], 0.999)
            row = {}
            for nm in SCEN:
                k, sc, _ = data[nm]
                flag = sc[s] > thr
                if k:
                    gf = flag[:, :k]
                    row[nm] = {
                        "flag_membro_grupo": round(float(gf.mean()), 4),
                        "flag_honesto_no_painel": round(
                            float(flag[:, k:].mean()), 4),
                        "q_ge1": round(float((gf.sum(axis=1) >= 1).mean()), 4),
                        "q_ge3": round(float((gf.sum(axis=1) >= 3).mean()), 4),
                        "q_maioria": round(float(
                            (gf.sum(axis=1) >= (k + 1) // 2).mean()), 4)}
                else:
                    row[nm] = {"flag_operador": round(float(flag.mean()), 4)}
            entry[s] = row
        res["resultados"][f"limiar_calibrado_{calib}"] = entry
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
