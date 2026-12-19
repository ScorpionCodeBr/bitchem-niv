"""Auditoria de integridade do nanocosmo forward (Frente E, 2026-12-17).

Somente leitura: nunca escreve no estado, nunca avança rodada, nunca busca
preço por conta própria. Você informa o preço real atual do BTC (buscado fora,
com hora) via --btc-atual/--btc-hora; sem isso, o item de coerência externa
reprova de propósito, para a auditoria não fingir verificação que não fez.

Uso:
    python3 hard_forward_audit.py --btc-atual 45190.96 \
        --btc-hora 2026-12-17T07:21:10+00:00

Fiat é só termômetro. Saída em português, PASSOU/REPROVOU por item.
Código de saída: 0 se tudo passou, 1 se algum item reprovou.
"""
import argparse
import json
import math
import sys
from collections import Counter
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

FUSO = ZoneInfo('America/Sao_Paulo')
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ESTADO_PADRAO = AQUI.parent / "state" / "simulator_state" / "nanocosm_forward.json"
ATIVOS = ["BTC", "NIV", "VOL", "sNIV", "bNIV"]
PERSONALIDADES = ["conservador", "poupador", "comerciante", "tomador",
                  "especulador", "arbitrador", "fundo", "maximalista"]
TOL = 1e-6

# --estado aceita arquivo de terceiro: sem teto, estado de 70 MiB era
# lido e auditado inteiro e 20.000 clientes eram processados
# (2026-12-18). Mesmos tetos declarados do advance() e do pontuador:
# 64 MiB conferidos por stat antes de ler, 3.000 clientes (10x os 300),
# aninhamento patologico e constantes nao finitas viram ValueError.
ESTADO_TETO_BYTES = 64 * 1024 * 1024
ESTADO_TETO_CLIENTES = 3000

resultados = []


def _carregar_estado(caminho):
    tamanho = caminho.stat().st_size
    if tamanho > ESTADO_TETO_BYTES:
        raise ValueError(
            f"estado acima do teto declarado ({tamanho} > "
            f"{ESTADO_TETO_BYTES} bytes); nao lido nem auditado")

    def _constante(nome):  # NaN / Infinity / -Infinity do json
        raise ValueError(f"constante nao finita no estado: {nome}")

    try:
        estado = json.loads(caminho.read_text(), parse_constant=_constante)
    except RecursionError:
        raise ValueError(
            "estado com aninhamento patologico; rejeitado") from None
    if not isinstance(estado, dict):
        raise ValueError("estado nao e um objeto JSON; rejeitado")
    clientes = estado.get("clients")
    if clientes is not None and (not isinstance(clientes, list)
                                  or len(clientes) > ESTADO_TETO_CLIENTES):
        raise ValueError(
            f"clients invalido ou acima do teto "
            f"({ESTADO_TETO_CLIENTES}); rejeitado")
    return estado


def item(nome, passou, detalhe):
    resultados.append((nome, bool(passou), detalhe))
    print(f"[{'PASSOU' if passou else 'REPROVOU'}] {nome} — {detalhe}")


def fmt(x, casas=4):
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def main():
    ap = argparse.ArgumentParser(description="Auditoria somente-leitura do forward")
    ap.add_argument("--estado", default=str(ESTADO_PADRAO))
    ap.add_argument("--btc-atual", type=float, default=None,
                    help="preço real atual do BTC em USD (termômetro), buscado por você")
    ap.add_argument("--btc-hora", default=None,
                    help="hora ISO da cotação informada, ex. 2026-12-17T07:21:10+00:00")
    args = ap.parse_args()

    caminho = Path(args.estado)
    agora = datetime.now(timezone.utc)
    print(f"Auditoria do forward — {agora.astimezone(FUSO).isoformat(timespec='seconds')}")
    print(f"Estado: {caminho} (somente leitura; nada será escrito nem avançado)\n")

    try:
        estado = _carregar_estado(caminho)
    except Exception as e:  # arquivo ilegível reprova tudo o resto
        item("arquivo de estado legível", False, f"erro ao ler/parsear: {e}")
        return 1

    campos = ["genesis_date", "genesis_btc_usd", "last_btc_usd", "last_update",
              "niv_index", "premium", "reserve_pool", "rounds", "clients"]
    faltam = [c for c in campos if c not in estado]
    item("campos obrigatórios presentes", not faltam,
         "todos presentes" if not faltam else f"faltam: {faltam}")
    if faltam:
        return 1

    clientes = estado["clients"]
    vivos = [c for c in clientes if not c.get("bankrupt")]
    falidos = [c for c in clientes if c.get("bankrupt")]
    genesis = datetime.fromisoformat(estado["genesis_date"])
    ultimo = datetime.fromisoformat(estado["last_update"])

    # --- população e gênese -------------------------------------------------
    contagem = Counter(c["kind"] for c in clientes)
    item("300 clientes, 8 personalidades",
         len(clientes) == 300 and set(contagem) == set(PERSONALIDADES),
         f"{len(clientes)} clientes; " +
         ", ".join(f"{k}={contagem[k]}" for k in PERSONALIDADES))

    try:
        sys.path.insert(0, str(AQUI))
        from nanocosm import make_clients
        genese = make_clients(300, seed=7)
        dif = max(abs(a["initial"] - b["initial"]) for a, b in zip(clientes, genese, strict=True))
        tipos_ok = all(a["kind"] == b["kind"] for a, b in zip(clientes, genese, strict=True))
        item("gênese reproduzível (seed 7, saldos iniciais intactos)",
             dif == 0.0 and tipos_ok,
             f"maior diferença de saldo inicial = {dif:.3g}; tipos conferem: {'sim' if tipos_ok else 'não'}")
    except Exception as e:
        item("gênese reproduzível (seed 7, saldos iniciais intactos)", False,
             f"não foi possível regenerar a gênese: {e}")

    # --- pesos ---------------------------------------------------------------
    desvios = [abs(sum(c["w"].values()) - 1.0) for c in vivos]
    item("pesos dos vivos somam 1",
         bool(desvios) and max(desvios) < TOL,
         f"{len(vivos)} vivos; maior desvio = {max(desvios) if desvios else float('nan'):.3g} (tol. {TOL:g})")

    ativos_ok = all(sorted(c["w"]) == sorted(ATIVOS) for c in clientes)
    pesos = [v for c in clientes for v in c["w"].values()]
    item("ativos exatos e pesos entre 0 e 1",
         ativos_ok and all(0.0 <= v <= 1.0 for v in pesos),
         f"ativos {'ok' if ativos_ok else 'divergem'}; peso mínimo = {fmt(min(pesos), 6)}, máximo = {fmt(max(pesos), 6)}")

    zerados = all(c["wealth"] == 0.0 and all(v == 0.0 for v in c["w"].values())
                  for c in falidos)
    item("falidos zerados (riqueza e pesos)",
         zerados,
         f"{len(falidos)} falidos" +
         ("; regra ainda não exercitada no forward" if not falidos
          else "; todos zerados" if zerados else "; há falido não zerado"))

    min_razao = min((c["wealth"] / c["initial"] for c in vivos), default=float("nan"))
    item("vivos acima do limiar de falência (15% do inicial)",
         bool(vivos) and all(c["wealth"] > 0 for c in vivos) and min_razao >= 0.15,
         f"menor razão riqueza/inicial entre vivos = {fmt(min_razao * 100, 2)}%")

    # --- conservação ---------------------------------------------------------
    dif_ind = max((abs(c["wealth"] - c["initial"] - c["pnl"]) for c in vivos),
                  default=float("nan"))
    item("conservação individual: riqueza = inicial + PnL (vivos)",
         dif_ind < 1e-9, f"maior diferença = {dif_ind:.3g}")

    soma_inicial = sum(c["initial"] for c in clientes)
    soma_pnl = sum(c["pnl"] for c in clientes)
    soma_riqueza = sum(c["wealth"] for c in clientes)
    residuo = soma_inicial + soma_pnl - soma_riqueza - estado["reserve_pool"]
    item("conservação total: inicial + PnL = riqueza + reserve_pool",
         abs(residuo) < 1e-9,
         f"inicial {fmt(soma_inicial, 2)} + PnL {fmt(soma_pnl, 2)} = "
         f"riqueza {fmt(soma_riqueza, 2)} + reserva {fmt(estado['reserve_pool'], 2)}; "
         f"resíduo = {residuo:.3g} (resíduo negativo denunciaria bad debt absorvido)")

    reserva = estado["reserve_pool"]
    item("reserve_pool coerente",
         reserva >= 0 and (bool(falidos) or reserva == 0.0),
         f"reserve_pool = {fmt(reserva, 6)} com {len(falidos)} falidos"
         + ("" if falidos else " (sem falência, reserva tem de ser zero)"))

    if vivos and soma_riqueza > 0:
        aloc = {a: sum(c["wealth"] * c["w"][a] for c in vivos) / soma_riqueza
                for a in ATIVOS}
        item("riqueza total e alocação agregada",
             abs(sum(aloc.values()) - 1.0) < TOL,
             f"riqueza total recomputada = {fmt(soma_riqueza, 2)} "
             f"(o estado não guarda campo de total para cruzar); alocação: " +
             ", ".join(f"{a} {fmt(aloc[a] * 100, 1)}%" for a in ATIVOS))
    else:
        item("riqueza total e alocação agregada", False, "sem vivos ou riqueza zero")

    numericos = [estado["niv_index"], estado["premium"], estado["reserve_pool"],
                 estado["last_btc_usd"], estado["genesis_btc_usd"]] + \
                [c[k] for c in clientes for k in ("wealth", "initial", "peak", "pnl", "max_dd")] + pesos
    item("sem NaN/infinito e sem riqueza negativa",
         all(math.isfinite(x) for x in numericos) and all(c["wealth"] >= 0 for c in clientes),
         f"{len(numericos)} números conferidos; riqueza mínima = {fmt(min(c['wealth'] for c in clientes), 6)}")

    dd_ok = all(c["peak"] >= c["wealth"] - 1e-12 and -1.0 <= c["max_dd"] <= 0.0
                for c in clientes)
    item("peak/max_dd coerentes",
         dd_ok,
         f"max_dd entre {fmt(min(c['max_dd'] for c in clientes) * 100, 2)}% e "
         f"{fmt(max(c['max_dd'] for c in clientes) * 100, 2)}%; peak >= riqueza para todos: {'sim' if dd_ok else 'não'}")

    # --- relógio e rodadas ----------------------------------------------------
    decorrido_h = (ultimo - genesis).total_seconds() / 3600
    esperadas = decorrido_h * 2  # cadência declarada: 1 rodada / 30 min
    rodadas = estado["rounds"]
    tol_rodadas = max(2.0, 0.02 * esperadas)
    item("rodadas vs tempo decorrido (cadência de 30 min)",
         abs(rodadas - esperadas) <= tol_rodadas,
         f"gênese {genesis.astimezone(FUSO).isoformat(timespec='seconds')} → "
         f"última rodada {ultimo.astimezone(FUSO).isoformat(timespec='seconds')}: "
         f"{fmt(decorrido_h, 2)} h decorridas, {fmt(esperadas, 1)} rodadas esperadas, "
         f"{rodadas} registradas (diferença {fmt(rodadas - esperadas, 1)}, tol. ±{fmt(tol_rodadas, 1)}); "
         f"intervalo médio = {fmt(decorrido_h * 60 / rodadas, 2)} min/rodada")

    idade_min = (agora - ultimo).total_seconds() / 60
    item("last_update coerente e fresco",
         ultimo >= genesis and idade_min >= -1 and idade_min <= 60,
         f"idade da última atualização = {fmt(idade_min, 1)} min "
         f"(reprova se futura ou parada há mais de 60 min)")

    mtime = datetime.fromtimestamp(caminho.stat().st_mtime, tz=timezone.utc)
    dif_mtime = abs((mtime - ultimo).total_seconds()) / 60
    item("mtime do arquivo vs last_update",
         dif_mtime <= 5,
         f"diferença = {fmt(dif_mtime, 2)} min (escrita fora do advance() denunciaria edição manual)")

    # --- preços e índice -------------------------------------------------------
    var_btc = estado["last_btc_usd"] / estado["genesis_btc_usd"] - 1
    var_niv = estado["niv_index"] - 1
    item("índice NIV e premium em faixa",
         estado["niv_index"] > 0 and -0.08 <= estado["premium"] <= 0.08,
         f"NIV = {fmt(estado['niv_index'])} ({fmt(var_niv * 100, 2)}% desde a gênese); "
         f"premium = {fmt(estado['premium'] * 100, 3)}% (clamp do código: ±8%)")

    if args.btc_atual:
        dif_ext = args.btc_atual / estado["last_btc_usd"] - 1
        item("last_btc coerente com o preço real informado",
             estado["last_btc_usd"] > 0 and abs(dif_ext) <= 0.03,
             f"last_btc = US$ {fmt(estado['last_btc_usd'], 2)} "
             f"({fmt(var_btc * 100, 2)}% desde a gênese de US$ {fmt(estado['genesis_btc_usd'], 2)}); "
             f"preço real informado = US$ {fmt(args.btc_atual, 2)}"
             + (f" às {args.btc_hora}" if args.btc_hora else "")
             + f"; diferença = {fmt(dif_ext * 100, 3)}% (tol. ±3%)")
    else:
        item("last_btc coerente com o preço real informado", False,
             "você não informou --btc-atual; sem cotação externa buscada, "
             "esta auditoria não finge ter verificado")

    # --- rastreabilidade --------------------------------------------------------
    tem_historico = any(k in estado for k in ("history", "historico", "series", "rounds_log"))
    item("histórico guardado para repontuar horizontes e a VOL",
         tem_historico,
         "estado guarda só o retrato atual: sem série de preços/índices por rodada, "
         "os horizontes de 1/2/3 dias e a absorção da VOL (≥3×) não são "
         "reproduzíveis a partir do estado — só pelos relatórios de rodada"
         if not tem_historico else "série presente no estado")

    falhas = [n for n, ok, _ in resultados if not ok]
    print(f"\nResumo: {len(resultados) - len(falhas)}/{len(resultados)} itens passaram.")
    if falhas:
        print("Reprovados: " + "; ".join(falhas))
    print(f"Retrato: rodada {rodadas}, NIV {fmt(estado['niv_index'])}, "
          f"{len(falidos)} falências, BTC US$ {fmt(estado['last_btc_usd'], 2)} "
          f"(termômetro), riqueza total {fmt(soma_riqueza, 2)}.")
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
