"""Frente D — passe adversarial hostil do desenho NIV/BitChem (local, sem rede).

Regra deste arquivo: NAO replicar a formula do desenho como prova. Cada
ataque nega uma premissa que o desenho/simulador assume de graca:

  A1  tomador novo sempre aparece travando 4x BTC mesmo no crash lento
      (o R que persegue o mercado cristaliza a promessa; quem paga?);
  A2  resgate ordenado / fila justa quando a cobertura ja caiu;
  A3  preco de mercado/oraculo honesto e profundo;
  A4  arbitragem instantanea (controlador sem atraso de resposta);
  A5  sempre ha comprador para a VOL (gate "so do excedente" = trava);
  A6  reserva de 25% e defesa real (velocidade de deploy + quem repõe);
  A7  cap k=7 + stake fixo detem Sybil quando o ganho escala com Q;
  A8  evidencias de codigo: o simulador cria BTC de taxa, liquida
      piorando a cobertura a premio, e cunha 20% da oferta no crash.

Unidades normalizadas: Q = credito senior inicial = 1. Nenhum preco de
moeda e inventado: tudo e razao (cobertura, % de Q, % da oferta) sob
hipoteses de comportamento declaradas e variadas em grade. Fiat e so
termometro (indice externo de medicao), nunca alvo.

Uso: python3 hard_adversarial.py   (segundos, deterministico, sem rede)
"""

from __future__ import annotations

import json
import math
import random

# ---------------------------------------------------------------- helpers

def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def attack(id_, titulo, premissa, severidade, veredito, quem_paga, dano, detalhe):
    return {
        "id": id_, "titulo": titulo, "premissa_atacada": premissa,
        "severidade": severidade, "veredito": veredito,
        "quem_paga": quem_paga, "dano": dano, "detalhe": detalhe,
    }


# ---------------------------------------------------------------- A1
def a1_crash_lento_sem_tomador(crash: float = -0.80, dias: int = 365,
                               impacto: float = 0.10) -> dict:
    """BTC cai devagar; demanda senior no indice fica (hipotese FAVORAVEL).

    O mercado em BTC/moeda sobe 1/(1+crash)x. O R persegue com o teto do
    desenho (0,5%/dia, ganho 0,10). Premissa negada: nenhum tomador novo
    trava BTC caindo, ninguem faz top-up — o colateral em BTC e fixo.
    Liquidacao abaixo de 1,5 compra senior no mercado pagando impacto.
    """
    supply, r_ratio, collateral = 1.0, 1.0, 4.0   # R/R0; colateral em xQ0
    pago_senior_btc = 0.0
    dia_cov15 = dia_cov10 = None
    for dia in range(1, dias + 1):
        btc_idx = math.exp(math.log1p(crash) * dia / dias)     # 1 -> 0,20
        mkt_btc = 1.0 / btc_idx                                # BTC/moeda / R0
        prem = math.log(mkt_btc / r_ratio)
        r_ratio *= math.exp(max(-0.005, min(0.005, 0.10 * prem)))
        cov = collateral / (supply * r_ratio)
        if cov < 1.5 and dia_cov15 is None:
            dia_cov15 = dia
        if cov < 1.0 and dia_cov10 is None:
            dia_cov10 = dia
        if cov < 1.5 and supply > 0 and collateral > 0:
            burn = min(0.02 * supply, supply)
            custo = burn * mkt_btc * (1.0 + impacto)  # compra forcada c/ impacto
            if custo > collateral:
                burn *= collateral / custo
                custo = collateral
            collateral -= custo
            supply -= burn
            pago_senior_btc += custo
    claim_restante = supply * r_ratio
    haircut_restante = max(0.0, 1.0 - collateral / claim_restante) if claim_restante else 0.0
    # sem liquidacao nenhuma: cobertura final so pelo ratchet do R
    return {
        "crash": crash, "dias": dias, "impacto_liquidacao": impacto,
        "R_final_x_R0": round(r_ratio, 3),
        "cobertura_sem_tomador_novo_final": round(collateral / claim_restante, 3) if claim_restante else None,
        "dia_cobertura_abaixo_1_5": dia_cov15,
        "dia_cobertura_abaixo_1_0": dia_cov10,
        "supply_restante_frac": round(supply, 3),
        "haircut_senior_restante": round(haircut_restante, 4),
        "colateral_restante_xQ0": round(collateral, 3),
    }


def ataque_a1() -> dict:
    grade = [a1_crash_lento_sem_tomador(c, d, i)
             for c in (-0.75, -0.80, -0.90) for d in (180, 365) for i in (0.0, 0.10)]
    pior = max(grade, key=lambda g: g["haircut_senior_restante"])
    # identidade de balanco (nao e a formula do desenho): pool indice =
    # 4*(1+crash); senior indice = 1 se o R cumprir a promessa de nivel.
    balanco = {f"crash_{int(c*100)}%": round(max(0.0, 1.0 - 4.0 * (1 + c)), 3)
               for c in (-0.70, -0.75, -0.80, -0.90)}
    return attack(
        "A1", "Crash lento do BTC sem tomador novo: o R ratcheta a promessa",
        "tomador/top-up infinito a 400% durante a queda; CR 400% basta",
        "critica", "quebra alem de -75% (com custos, antes); aguenta ate ~-70%",
        "primeiro o junior/tomador (equity zerada), depois o senior que ficou",
        f"crash -80%/365d: a liquidacao salva o senior restante encolhendo a "
        f"oferta a 14,7% (8,3% com impacto de 10%) — a moeda quase some; "
        f"crash -90%/365d: colateral esgota, {pior['supply_restante_frac']:.1%} da oferta "
        f"fica com haircut de {pior['haircut_senior_restante']:.0%}; "
        f"balanco puro sem custos: {balanco}",
        {"grade": grade, "haircut_balanco_sem_custos": balanco,
         "leitura": "flash crash: R nao subiu, senior paga em indice e a "
                    "cobertura em BTC fica; crash lento: R cristaliza, "
                    "tomador paga ate zerar e o resto e haircut senior. "
                    "A velocidade da queda decide quem paga — premissa "
                    "distributiva escondida, nao declarada."})


# ---------------------------------------------------------------- A2
def ataque_a2() -> dict:
    """Cobertura 0,9 pos-ratchet: servico sequencial a R cheio."""
    cov, cap_dia = 0.90, 0.02
    pagos_cheio = cov                      # fracao da oferta paga a 100%
    zerados = 1.0 - cov
    dias_fila = pagos_cheio / cap_dia
    # posicao no fim da fila: espera dias_fila, recebe 0; desconto racional
    # de um claim que so paga se estiver nos primeiros 90% da fila
    cenarios = []
    for c in (1.20, 1.00, 0.90, 0.75):
        cenarios.append({
            "cobertura": c,
            "frac_paga_a_100%": min(c, 1.0),
            "frac_zerada": round(max(0.0, 1.0 - c), 3),
            "recuperacao_coletiva_se_rateio": min(c, 1.0),
            "dias_de_fila_ate_esgotar_a_2pct_dia": round(min(c, 1.0) / cap_dia, 1),
            "incentivo_corrida": "nenhum" if c >= 1.0 else
                f"correr paga 100%, esperar paga {min(c,1.0):.0%} em media e 0% no fim da fila",
        })
    return attack(
        "A2", "Corrida de resgate com servico sequencial (first-mover leva tudo)",
        "resgate ordenado; ou, se nao ha resgate sob demanda, saida so no secundario",
        "alta", "quebra a paridade/equidade quando cobertura <1; aguenta solvencia se >=1",
        "quem esta no fim da fila (haircut 100%); quem vende a posicao na fila com desconto",
        f"a cobertura 0,90: {pagos_cheio:.0%} da oferta sai a 100%, {zerados:.0%} zera, "
        f"fila de {dias_fila:.0f} dias ao teto de 2%/dia — corrida e racional mesmo "
        "com recuperacao coletiva de 90%",
        {"cenarios": cenarios,
         "dilema": "resgate sob demanda a R => corrida sequencial; sem resgate "
                   "sob demanda => o piso e discricionario do controlador e o "
                   "desconto secundario nao tem arbitragem que o feche. O "
                   "desenho precisa escolher e declarar qual dos dois."})


# ---------------------------------------------------------------- A3
def ataque_a3() -> dict:
    """Oraculo/mercado fino: premio falso sobe o R; desconto falso drena reserva."""
    dias, prem_falso = 10, 0.10
    dln_r = min(0.005, 0.10 * math.log1p(prem_falso))   # teto do desenho
    r_alta = math.exp(dln_r * dias) - 1.0               # claim senior +x% de Q
    linhas = []
    for alpha in (0.05, 0.20, 0.50):                    # fatia do atacante na oferta
        for profundidade in (0.001, 0.01, 0.05):        # volume diario / Q
            # custo de empurrar +10% por 10 dias: slippage medio ~5% sobre
            # o volume que ele precisa atravessar (hipotese declarada)
            custo = profundidade * dias * 0.05
            ganho = alpha * r_alta                      # extrai do colateral mutualizado
            linhas.append({"alpha_atacante": alpha, "profundidade_diaria_frac_Q": profundidade,
                           "ganho_frac_Q": round(ganho, 4), "custo_frac_Q": round(custo, 4),
                           "lucro_frac_Q": round(ganho - custo, 4)})
    # desconto falso: preco verdadeiro 0,80R, oraculo mostra 0,95R; recompra
    # da reserva paga 0,95 por algo que vale 0,80, 2% da reserva/dia, 20 dias
    reserva, gasto = 0.25, 0.0
    for _ in range(20):
        s = reserva * 0.02
        gasto += s
        reserva -= s
    perda_reserva = gasto * (0.95 - 0.80) / 0.95
    return attack(
        "A3", "Preco manipulado em mercado fino move R e drena a reserva",
        "preco de mercado honesto, profundo e instantaneo (o simulador le demand/supply direto)",
        "alta", "quebra sem oraculo especificado; aguenta com TWAP multi-venue + profundidade minima",
        "tomadores honestos (claim inflado mutualizado) e a reserva (recompra superfaturada)",
        f"premio falso de +10% por {dias} dias eleva o R {r_alta:.1%} (claim +{r_alta:.1%} de Q); "
        f"desconto falso drena {gasto:.1%} de Q da reserva com perda de {perda_reserva:.2%} de Q em 20 dias",
        {"premio_falso_grade": linhas,
         "reserva_gasta_frac_Q_20d": round(gasto, 4),
         "perda_reserva_frac_Q": round(perda_reserva, 4),
         "leitura": "lucro positivo sempre que profundidade diaria < ~2% de Q "
                    "para alpha>=20%. O desenho nao especifica fonte de preco: "
                    "essa e a superficie de ataque inteira."})


# ---------------------------------------------------------------- A4
def ataque_a4() -> dict:
    """Controlador com atraso de resposta d: fluxo decide pelo premio de d dias atras."""
    def simula(atraso: int, choque: float = 0.05, dias: int = 365) -> dict:
        p_hist = [choque] * (atraso + 1)
        p, churn, flips, sinal_ant, no_teto = choque, 0.0, 0, 0, 0
        max_abs = abs(p)
        for _ in range(dias):
            p_atrasado = p_hist[0]
            fluxo = 0.0
            if abs(p_atrasado) > 0.01:                  # deadband do desenho
                fluxo = max(-0.02, min(0.02, 0.35 * p_atrasado))
            if abs(fluxo) >= 0.02:
                no_teto += 1
            churn += abs(fluxo)
            sinal = 1 if fluxo > 0 else (-1 if fluxo < 0 else 0)
            if sinal and sinal_ant and sinal != sinal_ant:
                flips += 1
            if sinal:
                sinal_ant = sinal
            p = p - fluxo                               # oferta mexe no preco (demanda fixa)
            max_abs = max(max_abs, abs(p))
            p_hist = p_hist[1:] + [p]
        return {"atraso_dias": atraso, "premio_max_abs": round(max_abs, 4),
                "premio_final": round(p, 4), "inversoes_mint_burn": flips,
                "churn_oferta_ano_frac": round(churn, 3),
                "dias_no_teto_2pct": no_teto}
    grade = [simula(d) for d in (0, 1, 3, 7, 14, 30)]
    return attack(
        "A4", "Controlador oscila com atraso de resposta de tomador/detentor",
        "arbitragem instantanea ao juro (supply_gain 0,35 aplicado no mesmo dia)",
        "alta", "quebra com atraso >=7 dias nesta parametrizacao; aguenta atraso <=1 dia",
        "detentor (premio/desconto oscilante) e tomador (juro batendo nos tetos -20%/+50%)",
        "choque inicial de +5%: " + "; ".join(
            f"atraso {g['atraso_dias']}d -> premio max {g['premio_max_abs']:.1%}, "
            f"{g['inversoes_mint_burn']} inversoes, churn {g['churn_oferta_ano_frac']:.0%} da oferta/ano"
            for g in grade if g["atraso_dias"] in (1, 7, 14)),
        {"grade": grade,
         "leitura": "ganho 0,35/dia e agressivo: qualquer lag realista de "
                    "tomador (mover BTC, aprovar, travar) transforma correcao "
                    "em ciclo-limite mint/burn no teto de 2%/dia. O simulador "
                    "nunca ve isso porque a resposta e no mesmo passo."})


# ---------------------------------------------------------------- A5
def ataque_a5() -> dict:
    """VOL: gate do excedente protege o pool e aprisiona o detentor."""
    linhas = []
    for f in (0.75, 0.50, 0.25, 0.10):                  # espessura junior/pool
        for sigma in (0.49, 1.00):                      # vol realizada / estresse
            for dias in (30, 90):
                sd = sigma * math.sqrt(dias / 365)
                mu = -0.5 * sigma**2 * dias / 365
                p_wipe = norm_cdf((math.log(1 - f) - mu) / sd)
                linhas.append({"espessura": f, "sigma": sigma, "dias": dias,
                               "prob_junior_zerar": round(p_wipe, 4),
                               "elasticidade_NAV": round(1.0 / f, 2)})
    # pool -60% (senior ainda 1,6x coberto): NAV junior -80%; sem comprador,
    # saida forcada a desconto de 50-100% sobre o NAV restante
    nav_apos = (4.0 * 0.40 - 1.0) / 3.0
    return attack(
        "A5", "VOL sem comprador na crise: o gate do excedente vira trava",
        "liquidez secundaria da VOL quando o resgate no pool fecha",
        "alta (VOL) / media (sistema)",
        "aguenta o senior; quebra a promessa implicita de liquidez da VOL",
        "detentor da VOL forcado a vender; contagio se ele tambem detem NIV",
        f"pool -60% com senior intacto (cobertura 1,6x): NAV da VOL {nav_apos:.0%} do inicial; "
        "sem bid, saida forcada perde 90-100% do capital; elasticidade do NAV "
        "vai de 1,33x (f=75%) a 10x (f=10%)",
        {"prob_wipe_grade": linhas, "nav_vol_pool_menos60": round(nav_apos, 3),
         "leitura": "o gate e correto para solvencia e brutal para liquidez: "
                    "exatamente quando a VOL mais cai, o resgate fecha e o "
                    "comprador racional espera o wipe. VOL nao pode ser "
                    "vendida como 'resgatavel'; e claim alavancado travado "
                    "em estresse, e o preco secundario pode ser zero com "
                    "NAV positivo."})


# ---------------------------------------------------------------- A6
def ataque_a6() -> dict:
    """Reserva 25%: deploy lento, reposicao lenta, valor em BTC pro-ciclico."""
    # demanda cai 50% e NAO volta (nega mean-reversion do simulador).
    # So a reserva defende: gasta 2% dela/dia, compra <=1% da oferta/dia.
    demanda, supply, reserva_q = 0.50, 1.0, 0.25
    preco_hist = []
    for dia in range(90):
        preco = demanda / supply
        preco_hist.append(preco)
        gasto = reserva_q * 0.02
        compra = min(gasto / preco, 0.01 * supply)
        gasto = compra * preco
        reserva_q -= gasto
        supply -= compra
    # reposicao: taxa do tomador 5% a.a., metade p/ reserva, base = oferta;
    # se so 30% da oferta e divida ativa pagante, cai proporcional
    reposicao = {f"base_pagante_{b:.0%}": round(0.125 / (0.05 * 0.5 * b), 1)
                 for b in (1.0, 0.30, 0.10)}
    return attack(
        "A6", "Reserva insuficiente na velocidade e na reposicao",
        "demanda volta sozinha (mean-reversion) e taxa de tomador repoe a reserva",
        "media", "aguenta com ressalva: a defesa real e o resgate, a reserva e marginal",
        "detentor durante o desconto prolongado; reserva futura (anos de taxa)",
        f"demanda -50% permanente, so reserva defendendo: preco {preco_hist[0]:.2f} -> "
        f"{preco_hist[29]:.2f} em 30d, {preco_hist[89]:.2f} em 90d; repor metade da reserva "
        f"leva {reposicao} anos conforme base pagante",
        {"preco_dia1_30_90": [round(preco_hist[i], 3) for i in (0, 29, 89)],
         "anos_repor_metade_reserva": reposicao,
         "leitura": "2% da reserva/dia = meia-vida de 34 dias; a reserva em BTC "
                    "tambem cai com o crash que ela deveria combater "
                    "(pro-ciclica em indice). E no simulador ela e reposta por "
                    "BTC criado do nada (A8), entao o tamanho 'testado' dela "
                    "nunca foi pago por ninguem."})


# ---------------------------------------------------------------- A7
def ataque_a7() -> dict:
    """k=7 limita o tamanho do grupo, nao o numero de grupos."""
    stake, n_captura = 5.59, 11          # S' e maioria de 21 (PROGRESS)
    linhas = []
    for q in (0.05, 0.10, 0.50, 1.00):  # prob. de prova externa de controle comum
        linhas.append({"q_prova_externa": q,
                       "slash_esperado_11_stakes": round(q * n_captura * stake, 2),
                       "ganho_breakeven_captura": round(q * n_captura * stake, 2)})
    # ganho de captura escala com Q; stake fixo nao. Extracao de 0,1% de Q
    # ja supera o slash esperado (q=0,1) quando Q > 6150 unidades de stake.
    q_breakeven = (0.10 * n_captura * stake) / 0.001
    return attack(
        "A7", "Sybil apesar do k=7: fatiar em grupos e stake fixo vs ganho que escala",
        "identidade persistente e cara/rara; stake fixo detem em qualquer escala",
        "alta", "quebra com stake fixo e q baixo; aguenta so com stake proporcional a Q",
        "usuarios honestos (censura/extracao) e operadores honestos punidos por falso positivo",
        f"capturar 11/21 arrisca slash esperado de {0.10*n_captura*stake:.2f} unidades a q=0,1 "
        f"(stake total {n_captura*stake:.2f}); extrair 0,1% de Q paga a captura se "
        f"Q > {q_breakeven:,.0f} unidades — e Q cresce, o stake nao",
        {"grade_q": linhas, "Q_breakeven_extracao_0_1pct": round(q_breakeven),
         "leitura": "k=7 obriga o atacante a fatiar em ceil(11/7)=2 grupos: "
                    "custo linear pequeno. Identidade alugada/vendida transfere "
                    "o slash a quem nao controla. A defesa real e stake "
                    "proporcional ao valor sob custodia/extraivel + q perto "
                    "de 1 (prova autoautenticavel), nao o cap."})


# ---------------------------------------------------------------- A8
def ataque_a8() -> dict:
    """Evidencia executavel no codigo existente (importa, nao edita)."""
    import simulator as sim
    # (i) taxa cria BTC: mundo parado, reserva +10%/ano sem debitar ninguem
    p = sim.Params(btc_vol=0, demand_vol=0, demand_mean_reversion=0)
    s = sim.initial_state(p)
    r0, c0, sup0 = s.reserve_btc, s.collateral_btc, s.supply
    rng = random.Random(1)
    for _ in range(365):
        sim.step(s, p, rng)
    taxa_criada = s.reserve_btc - r0
    # (ii) liquidacao a premio piora a cobertura (compra caro com o cofre)
    p2 = sim.Params(btc_vol=0, demand_vol=0, demand_mean_reversion=0,
                    max_daily_flow=0.0)
    s2 = sim.initial_state(p2)
    s2.demand = 2_000_000.0
    s2.collateral_btc = 1.4 * s2.supply * s2.redemption_btc
    cov_antes = s2.coverage
    sim.step(s2, p2, random.Random(1))
    # (iii) crash -75%/ano: o simulador cunha e recebe colateral novo
    rets = tuple([math.log(0.25) / 365] * 365)
    p3 = sim.Params(btc_vol=0, demand_vol=0, demand_mean_reversion=0,
                    external_btc_returns=rets)
    s3 = sim.initial_state(p3)
    rng3 = random.Random(1)
    for _ in range(365):
        sim.step(s3, p3, rng3)
    return attack(
        "A8", "O simulador superestima a defesa (3 evidencias no codigo)",
        "taxa paga por alguem; liquidacao sempre melhora; tomador no crash",
        "media (evidencia) / alta (conclusoes tiradas dela)",
        "quebra a evidencia do simulador; o desenho em si fica sem teste valido nesses pontos",
        "quem confiar nos numeros: reserva e cobertura reportadas nao foram pagas",
        f"(i) reserva +{taxa_criada:.0f} BTC/ano (+{taxa_criada/r0:.0%}) sem debitar "
        f"colateral/oferta; (ii) liquidacao a premio 2x: cobertura {cov_antes:.2f} -> "
        f"{s2.coverage:.3f} em 1 dia; (iii) crash -75%: cunhou {s3.minted_coins:,.0f} moedas "
        f"({s3.minted_coins/1e6:.0%} da oferta) com colateral novo de tomadores imaginarios, "
        f"cobertura final {s3.coverage:.2f} (sem cunhagem seria ~{4.0/(s3.redemption_btc/0.01):.2f})",
        {"taxa_btc_criada_ano": round(taxa_criada, 1),
         "reserva_antes_depois": [r0, round(s.reserve_btc, 1)],
         "colateral_e_oferta_inalterados": [c0 == s.collateral_btc, sup0 == s.supply],
         "liquidacao_premio_cov_antes_depois": [round(cov_antes, 4), round(s2.coverage, 4)],
         "crash_minted": round(s3.minted_coins), "crash_cobertura": round(s3.coverage, 3),
         "crash_R_x": round(s3.redemption_btc / 0.01, 2)})


# ---------------------------------------------------------------- main
def main() -> None:
    ataques = [ataque_a1(), ataque_a2(), ataque_a3(), ataque_a4(),
               ataque_a5(), ataque_a6(), ataque_a7(), ataque_a8()]
    print("=" * 78)
    print("FRENTE D — ADVERSARIAL HOSTIL NIV/BitChem (premissas negadas, nao formulas)")
    print("=" * 78)
    for a in ataques:
        print(f"\n[{a['id']}] {a['titulo']}")
        print(f"  premissa atacada : {a['premissa_atacada']}")
        print(f"  severidade       : {a['severidade']}")
        print(f"  veredito         : {a['veredito']}")
        print(f"  quem paga        : {a['quem_paga']}")
        print(f"  dano             : {a['dano']}")
    print("\n" + "=" * 78)
    print(json.dumps(ataques, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
