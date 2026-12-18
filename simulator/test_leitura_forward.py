"""Ensaios do pontuador forward com estados SIMULADOS (rotulados).

Nenhum número aqui é preço real nem leitura real: são fixtures para
provar que os limiares pré-registrados são aplicados como escritos.
"""
import leitura_forward as lf


def _estado(linha_vencimento, vol=True):
    estado = {
        "genesis_btc_usd": 100.0,
        "margin_stop": {"adopted_at_round": 198},
        "history": [
            {"round": 198, "ts_utc": "2026-12-17T09:40:56+00:00",
             "btc_usd": 90.0, "niv_index": 0.99, "vol_index": 1.0,
             "alive": 300, "bad_debt": 0.0, "reserve_pool": 0.0},
            linha_vencimento]}
    if vol:
        estado["vol_series_start"] = {
            "round": 198, "ts_utc": "2026-12-17T09:40:56+00:00",
            "niv_index": 0.99, "btc_usd": 90.0}
    return estado


def _linha(ts="2026-12-23T09:40:00+00:00", niv=0.985, btc=88.0, vol=0.98,
           bad=0.0):
    return {"round": 480, "ts_utc": ts, "btc_usd": btc, "niv_index": niv,
            "vol_index": vol, "alive": 300, "bad_debt": bad,
            "reserve_pool": 0.0}


def test_antes_do_vencimento_nao_pontua():
    estado = _estado(_linha(ts="2026-12-22T09:40:00+00:00"))
    assert lf.pontuar(estado, "10d", ensaio=True) is None


def test_primeira_rodada_apos_vencimento_nao_a_melhor():
    estado = _estado(_linha(niv=0.94))  # -6%: reprova em 10d
    estado["history"].append(_linha(ts="2026-12-23T10:10:00+00:00", niv=1.0))
    estado["history"][-1]["round"] = 481
    r = lf.pontuar(estado, "10d", ensaio=True)
    assert r["rodada_pontuada"] == 480 and r["veredito"] == lf.REPROVOU
    assert r["ensaio"] and "ENSAIO" in r["rotulo"]


def test_limiares_10d_e_atraso():
    # -1,5% dentro de 2,9%; VOL -2% vs NIV no trecho -0,505% => 3,96x
    r = lf.pontuar(_estado(_linha()), "10d", ensaio=True)
    assert r["componentes"]["indice"]["veredito"] == lf.PASSOU
    assert r["componentes"]["absorcao_vol"]["razao"] > 3
    assert r["veredito"] == lf.PASSOU
    # mesma leitura 30h atrasada vira ressalva
    r = lf.pontuar(_estado(_linha(ts="2026-12-24T15:40:00+00:00")),
                   "10d", ensaio=True)
    assert r["veredito"] == lf.RESSALVA and r["ressalvas"]
    # -4% em 10d: ressalva (orçamento de 30d ainda não estourado)
    r = lf.pontuar(_estado(_linha(niv=0.96, vol=0.85)), "10d", ensaio=True)
    assert r["componentes"]["indice"]["veredito"] == lf.RESSALVA


def test_bad_debt_reprova_e_vol_ausente_limita():
    r = lf.pontuar(_estado(_linha(bad=0.01)), "10d", ensaio=True)
    assert r["veredito"] == lf.REPROVOU
    r = lf.pontuar(_estado(_linha(), vol=False), "10d", ensaio=True)
    assert r["veredito"] == lf.RESSALVA  # nunca PASSOU sem VOL


def test_clausula_pior_caso_30d():
    ts = "2027-01-12T09:40:00+00:00"
    # BTC -40%, NIV -12%: ressalva estendida, não reprovação
    r = lf.pontuar(_estado(_linha(ts=ts, niv=0.88, btc=60.0, vol=0.5)),
                   "30d", ensaio=True)
    assert r["componentes"]["indice"]["veredito"] == lf.RESSALVA
    # BTC -40%, NIV -16%: reprova pela cláusula
    r = lf.pontuar(_estado(_linha(ts=ts, niv=0.84, btc=60.0, vol=0.5)),
                   "30d", ensaio=True)
    assert r["veredito"] == lf.REPROVOU
    # período calmo, NIV -12%: sem extensão, reprova
    r = lf.pontuar(_estado(_linha(ts=ts, niv=0.88, btc=95.0, vol=0.5)),
                   "30d", ensaio=True)
    assert r["componentes"]["indice"]["veredito"] == lf.REPROVOU
    # subir +11% reprova igual (sem extensão positiva)
    r = lf.pontuar(_estado(_linha(ts=ts, niv=1.11, btc=60.0, vol=1.5)),
                   "30d", ensaio=True)
    assert r["componentes"]["indice"]["veredito"] == lf.REPROVOU


def test_trechos_de_desenho_separados():
    r = lf.pontuar(_estado(_linha()), "10d", ensaio=True)
    t = r["trechos_de_desenho"]
    assert t["desenho_antigo_genese_ate_rodada"]["delta_niv_pct"] == -1.0
    assert t["desenho_novo_da_rodada_ate_vencimento"]["rodada_inicial"] == 198


def _rejeita(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("entrada hostil aceita")


def test_nao_finito_nunca_pontua():
    # Antes: bad_debt/reserva NaN sumiam no max/min e a leitura PASSAVA.
    for campo, valor in (("bad_debt", float("nan")),
                         ("reserve_pool", float("nan")),
                         ("bad_debt", float("-inf")),
                         ("niv_index", float("nan")),
                         ("vol_index", float("inf")),
                         ("btc_usd", "88")):
        estado = _estado(_linha())
        estado["history"][1][campo] = valor
        _rejeita(lambda e=estado: lf.pontuar(e, "10d", ensaio=True))
    estado = _estado(_linha())
    estado["history"] = estado["history"] * (lf.HISTORY_TETO // 2 + 1)
    _rejeita(lambda: lf.pontuar(estado, "10d", ensaio=True))


def test_carga_com_teto_e_sem_constantes(tmp_path=None):
    import json
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "nan.json").write_text('{"genesis_btc_usd": NaN, "history": []}')
        _rejeita(lambda: lf._carregar_estado(d / "nan.json"))
        (d / "aninhado.json").write_text("[" * 200_000 + "]" * 200_000)
        _rejeita(lambda: lf._carregar_estado(d / "aninhado.json"))
        (d / "lista.json").write_text("[]")
        _rejeita(lambda: lf._carregar_estado(d / "lista.json"))
        grande = d / "grande.json"
        with open(grande, "wb") as f:  # esparso: stat rejeita sem ler
            f.truncate(lf.ESTADO_TETO_BYTES + 1)
        _rejeita(lambda: lf._carregar_estado(grande))
        (d / "ok.json").write_text(json.dumps(_estado(_linha())))
        r = lf.pontuar(lf._carregar_estado(d / "ok.json"), "10d", ensaio=True)
        assert r["veredito"] == lf.PASSOU
