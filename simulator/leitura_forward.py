#!/usr/bin/env python3
"""Pontuador determinístico das leituras forward da NIV (10d e 30d).

Limiares congelados em docs/pt-BR/criterios_forward_v1.md
(pré-registro 2026-12-17 + adendo margin stop). Este módulo NÃO cria
régua nova: só aplica mecanicamente o que já está registrado, para a
leitura não depender de alguém lembrar nem de conta de cabeça.

Regras aplicadas, tal como registradas:
- Pontuação = primeira rodada do history no vencimento ou depois dele;
  nunca a rodada mais favorável, nunca reconstruir o passado.
- Atraso > 24h da primeira rodada => ressalva de atraso declarada.
- Veredito = pior dos três componentes (índice, bad debt, absorção
  VOL); componente não mensurável/não decidível limita a no máximo
  PASSOU COM RESSALVA, nunca aprova.
- Dois trechos de desenho reportados separadamente (gênese -> rodada
  de adoção do margin stop; daí -> vencimento); o total gênese ->
  vencimento é rotulado como mistura declarada de dois desenhos.
- VOL só desde o início declarado da série (vol_series_start); a
  absorção desde a gênese continua não mensurável.
- Cláusula do pior caso (30d): BTC < -30% estende a ressalva negativa
  até -15% (exclusive); NIV <= -15% nesse cenário reprova.

Limites honestos que viajam no relatório: o history por rodada só
existe desde 2026-12-17 (rodadas anteriores não têm entrada); bad
debt é o acumulador explícito do motor (wealth negativo de falido) e
a reserva registrada — resíduo de conservação e haircut sênior não
são grandezas do nanocosmo (não há cofre nem ledger de resgate aqui),
portanto saem como NÃO MEDIDOS neste motor, nunca como zero provado.

Uso:
    python3 leitura_forward.py 10d          # pontua se venceu; senão sai 2
    python3 leitura_forward.py 30d --gravar # grava JSON+MD (idempotente)
    python3 leitura_forward.py 10d --estado x.json --ensaio
Ensaio exige --ensaio e rotula tudo como ENSAIO (data/estado
simulados); sem --ensaio, estado alternativo é recusado.
Fiat só termômetro; nenhum preço inventado.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ESTADO_PADRAO = BASE / "state" / "simulator_state" / "nanocosm_forward.json"
SAIDA_PADRAO = BASE / "state" / "leituras_forward"

# 06:10 -03 = 09:10 UTC (criterios_forward_v1.md)
VENCIMENTOS = {
    "10d": datetime(2026, 12, 23, 9, 10, tzinfo=timezone.utc),
    "30d": datetime(2027, 1, 12, 9, 10, tzinfo=timezone.utc),
}
# (passou, teto da ressalva) em % de |variação| do índice desde a gênese
LIMIARES_INDICE = {"10d": (2.9, 5.0), "30d": (5.0, 10.0)}
PASSOU, RESSALVA, REPROVOU = "PASSOU", "PASSOU COM RESSALVA", "REPROVOU"
ORDEM = {PASSOU: 0, RESSALVA: 1, REPROVOU: 2}

# Tetos declarados da entrada (2026-12-18, rapidez e qualidade): o
# pontuador aceitava --estado de qualquer tamanho (70 MiB pontuado,
# 300 mil linhas de history em ~5,3 s sob contencao, aninhamento de
# 200 mil niveis estourando RecursionError) e o json do Python aceita
# NaN/Infinity -- bad_debt=NaN ou reserve_pool=NaN sumiam no max/min e
# a leitura saia PASSOU. Mesmos 64 MiB do caminho advance(); history
# legitimo cresce 48/dia, 200 mil linhas sao ~11 anos de observacao.
# Nao finito nunca pontua: rejeita alto e claro, sem escrever nada.
ESTADO_TETO_BYTES = 64 * 1024 * 1024
HISTORY_TETO = 200_000


def _finito(valor, nome):
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) \
            or not math.isfinite(valor):
        raise ValueError(f"{nome} nao e numero finito: {valor!r}")
    return valor


def _carregar_estado(caminho):
    tamanho = caminho.stat().st_size
    if tamanho > ESTADO_TETO_BYTES:
        raise ValueError(
            f"estado acima do teto declarado ({tamanho} > "
            f"{ESTADO_TETO_BYTES} bytes); nao lido nem pontuado")

    def _constante(nome):  # NaN / Infinity / -Infinity do json
        raise ValueError(f"constante nao finita no estado: {nome}")

    try:
        estado = json.loads(caminho.read_text(), parse_constant=_constante)
    except RecursionError:
        raise ValueError(
            "estado com aninhamento patologico; rejeitado") from None
    if not isinstance(estado, dict):
        raise ValueError("estado nao e um objeto JSON; rejeitado")
    return estado


def _validar_estado(estado):
    """Campos consumidos pela pontuacao: finitos, history limitado."""
    if not isinstance(estado, dict):
        raise ValueError("estado nao e um objeto; rejeitado")
    history = estado.get("history", [])
    if not isinstance(history, list) or len(history) > HISTORY_TETO:
        raise ValueError(
            f"history invalido ou acima do teto ({HISTORY_TETO}); rejeitado")
    _finito(estado.get("genesis_btc_usd"), "genesis_btc_usd")
    for h in history:
        if not isinstance(h, dict):
            raise ValueError("linha de history nao e objeto; rejeitado")
        _finito(h.get("round"), "history.round")
        _finito(h.get("niv_index"), "history.niv_index")
        _finito(h.get("btc_usd"), "history.btc_usd")
        for campo in ("vol_index", "bad_debt", "reserve_pool", "alive"):
            if h.get(campo) is not None:
                _finito(h[campo], f"history.{campo}")
    inicio = estado.get("vol_series_start")
    if inicio:
        _finito(inicio.get("niv_index"), "vol_series_start.niv_index")
    return history


def _ts(texto):
    quando = datetime.fromisoformat(texto)
    if quando.tzinfo is None:
        raise ValueError(f"timestamp sem fuso: {texto!r}")
    return quando


def _pct(atual, base):
    return (atual / base - 1.0) * 100.0


def _pior(*vereditos):
    return max(vereditos, key=lambda v: ORDEM[v])


def _componente_indice(horizonte, delta_niv, delta_btc):
    passou, teto = LIMIARES_INDICE[horizonte]
    nota = None
    if horizonte == "30d" and delta_btc < -30.0 and delta_niv < 0:
        if delta_niv <= -15.0:
            return REPROVOU, "cláusula do pior caso: BTC < -30% e NIV <= -15%"
        if abs(delta_niv) > teto:
            nota = ("cláusula do pior caso aplicada: BTC < -30% estende a "
                    "ressalva negativa até -15% (exclusive)")
            return RESSALVA, nota
    if abs(delta_niv) <= passou:
        return PASSOU, nota
    if abs(delta_niv) <= teto:
        return RESSALVA, nota
    return REPROVOU, nota


def _componente_vol(estado, linha):
    inicio = estado.get("vol_series_start")
    if not inicio or linha.get("vol_index") is None:
        return RESSALVA, {"mensuravel": False,
                          "motivo": "sem série da VOL — nunca conta como aprovado"}
    delta_niv_trecho = _pct(linha["niv_index"], inicio["niv_index"])
    delta_vol = _pct(linha["vol_index"], 1.0)
    dados = {"mensuravel": True, "desde_rodada": inicio["round"],
             "desde_ts_utc": inicio["ts_utc"],
             "delta_vol_pct": round(delta_vol, 4),
             "delta_niv_no_trecho_pct": round(delta_niv_trecho, 4),
             "nota": "absorção só desde o início declarado da série; "
                     "desde a gênese é não mensurável"}
    if abs(delta_niv_trecho) < 0.10:
        dados["razao"] = None
        dados["motivo"] = "|ΔNIV| < 0,10% no trecho: razão não decidível"
        return RESSALVA, dados
    razao = abs(delta_vol) / abs(delta_niv_trecho)
    dados["razao"] = round(razao, 4)
    if razao >= 3:
        return PASSOU, dados
    if razao >= 2:
        return RESSALVA, dados
    return REPROVOU, dados


def pontuar(estado, horizonte, ensaio=False):
    """None se nenhuma rodada registrada alcançou o vencimento."""
    vencimento = VENCIMENTOS[horizonte]
    history = sorted(_validar_estado(estado), key=lambda h: h["round"])
    candidatas = [h for h in history if _ts(h["ts_utc"]) >= vencimento]
    if not candidatas:
        return None
    linha = candidatas[0]
    quando = _ts(linha["ts_utc"])
    atraso_h = (quando - vencimento).total_seconds() / 3600.0

    delta_niv = _pct(linha["niv_index"], 1.0)
    delta_btc = _pct(linha["btc_usd"], estado["genesis_btc_usd"])
    v_indice, nota_indice = _componente_indice(horizonte, delta_niv, delta_btc)

    # Bad debt em qualquer rodada registrada até a pontuação (acumulador
    # do motor) + reserva negativa em qualquer rodada registrada.
    ate = [h for h in history if h["round"] <= linha["round"]]
    bad = max([h.get("bad_debt", 0.0) or 0.0 for h in ate] + [0.0])
    reserva_min = min([h.get("reserve_pool", 0.0) for h in ate] + [0.0])
    v_bad = REPROVOU if (bad > 0 or reserva_min < 0) else PASSOU

    v_vol, dados_vol = _componente_vol(estado, linha)
    veredito = _pior(v_indice, v_bad, v_vol)
    ressalvas = []
    if atraso_h > 24:
        ressalvas.append(f"atraso: primeira rodada {atraso_h:.1f}h após o vencimento")
        if veredito == PASSOU:
            veredito = RESSALVA
    if abs(delta_btc) < 5.0:
        ressalvas.append("contexto: caminho calmo de BTC (|Δ| < 5%) não testa "
                         "a cascata de liquidação")

    # Dois trechos de desenho (adendo margin stop)
    adocao = (estado.get("margin_stop") or {}).get("adopted_at_round")
    trechos = None
    marco = next((h for h in history if h["round"] == adocao), None)
    if marco is not None and adocao:
        trechos = {
            "desenho_antigo_genese_ate_rodada": {
                "rodada": adocao, "ts_utc": marco["ts_utc"],
                "delta_niv_pct": round(_pct(marco["niv_index"], 1.0), 4),
                "delta_btc_pct": round(_pct(marco["btc_usd"],
                                            estado["genesis_btc_usd"]), 4)},
            "desenho_novo_da_rodada_ate_vencimento": {
                "rodada_inicial": adocao,
                "delta_niv_pct": round(_pct(linha["niv_index"],
                                            marco["niv_index"]), 4),
                "delta_btc_pct": round(_pct(linha["btc_usd"],
                                            marco["btc_usd"]), 4)},
            "nota": "o total gênese->vencimento mistura dois desenhos, "
                    "declarado; nenhum trecho sozinho tem o horizonte inteiro"}

    return {
        "ensaio": ensaio,
        "rotulo": ("ENSAIO — estado/data simulados, NÃO é a leitura real"
                   if ensaio else "leitura real de observação pós-v1.0"),
        "horizonte": horizonte,
        "vencimento_utc": vencimento.isoformat(),
        "rodada_pontuada": linha["round"],
        "ts_rodada_utc": linha["ts_utc"],
        "atraso_horas": round(atraso_h, 2),
        "niv_index": linha["niv_index"], "btc_usd_termometro": linha["btc_usd"],
        "delta_niv_desde_genese_pct": round(delta_niv, 4),
        "delta_btc_desde_genese_pct": round(delta_btc, 4),
        "vivos": linha.get("alive"),
        "componentes": {
            "indice": {"veredito": v_indice, "nota": nota_indice,
                       "limiares_pct": LIMIARES_INDICE[horizonte]},
            "bad_debt": {"veredito": v_bad, "bad_debt_acumulado": bad,
                         "reserva_minima_registrada": reserva_min,
                         "nao_medidos_neste_motor": [
                             "resíduo de conservação (sem ledger de resgate)",
                             "haircut sênior (sem cofre no nanocosmo)",
                             "rodadas anteriores ao history (2026-12-17)"]},
            "absorcao_vol": {"veredito": v_vol, **dados_vol}},
        "trechos_de_desenho": trechos,
        "ressalvas": ressalvas,
        "veredito": veredito,
        "consequencia_registrada": (
            "REPROVOU reabre o desenho (sem reescrever a régua); PASSOU prova "
            "só este caminho único com clientes fictícios — não prova adoção, "
            "liquidez nem estabilidade de década. NIV não é produto, adoção 0."),
    }


def _md(r):
    c = r["componentes"]
    return (f"# Leitura forward NIV {r['horizonte']} — {r['veredito']}\n\n"
            f"{r['rotulo']}. Vencimento {r['vencimento_utc']}; rodada pontuada "
            f"{r['rodada_pontuada']} em {r['ts_rodada_utc']} "
            f"(atraso {r['atraso_horas']}h).\n\n"
            f"- Índice NIV {r['niv_index']:.4f} "
            f"({r['delta_niv_desde_genese_pct']:+.2f}% desde a gênese); BTC "
            f"{r['delta_btc_desde_genese_pct']:+.2f}% (termômetro). "
            f"Componente: {c['indice']['veredito']}.\n"
            f"- Bad debt acumulado {c['bad_debt']['bad_debt_acumulado']}; "
            f"componente: {c['bad_debt']['veredito']} (não medidos neste motor: "
            f"{'; '.join(c['bad_debt']['nao_medidos_neste_motor'])}).\n"
            f"- Absorção VOL: {c['absorcao_vol']['veredito']} "
            f"{json.dumps({k: v for k, v in c['absorcao_vol'].items() if k != 'veredito'}, ensure_ascii=False)}.\n"
            f"- Trechos de desenho: {json.dumps(r['trechos_de_desenho'], ensure_ascii=False)}\n"
            f"- Ressalvas: {r['ressalvas'] or 'nenhuma'}\n\n"
            f"{r['consequencia_registrada']}\n")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("horizonte", choices=sorted(VENCIMENTOS))
    p.add_argument("--estado", type=Path, default=ESTADO_PADRAO)
    p.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    p.add_argument("--gravar", action="store_true")
    p.add_argument("--ensaio", action="store_true")
    a = p.parse_args(argv)
    if a.estado != ESTADO_PADRAO and not a.ensaio:
        p.error("estado alternativo só com --ensaio (a leitura real lê o estado vivo)")
    estado = _carregar_estado(a.estado)
    r = pontuar(estado, a.horizonte, ensaio=a.ensaio)
    if r is None:
        print(f"ainda não venceu / sem rodada registrada após "
              f"{VENCIMENTOS[a.horizonte].isoformat()} — nada pontuado")
        return 2
    print(_md(r))
    if a.gravar:
        a.saida.mkdir(parents=True, exist_ok=True)
        prefixo = "ENSAIO-" if a.ensaio else ""
        js = a.saida / f"{prefixo}leitura-{a.horizonte}.json"
        if js.exists() and not a.ensaio:
            print(f"já gravado em {js} — leitura real não se sobrescreve")
            return 0
        js.write_text(json.dumps(r, indent=2, ensure_ascii=False))
        js.with_suffix(".md").write_text(_md(r))
        print(f"gravado: {js}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
