"""Contagens e faixas das CLIs limitadas antes do trabalho (2026-12-18).

Antes: run_continuous --days 0/-5 gravava estado e linha de
historico sem avancar, em silencio; simulator --paths 0 estourava
IndexError; forward_emulado aceitava contagem zero/negativa/absurda,
faixa vazia ou fora do total, inicio negativo multiplo de 100 e
cenario adversarial inexistente (so quebrava depois de gerar os
caminhos). Contrato: tetos declarados a partir do uso documentado
(30 dias, 20/200 caminhos, 1.000/500/20 em faixas de 200), rejeicao
antes de ler/gravar estado ou gerar caminhos, e uso legitimo
documentado continua aceito. Sintetico; nenhum estado real e tocado.
"""
import forward_emulado as fe
import run_continuous as rc
import simulator as sim


def _rejeita(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError(f"aceito indevidamente: {fn.__name__}{args}")


def test_dias_e_caminhos_limitados():
    assert rc.DIAS_TETO == 366 and sim.CAMINHOS_TETO == 2000
    for ruim in (0, -5, 367, 10**9, True, 30.0):
        _rejeita(rc._validar_dias, ruim)
    for ruim in (0, -1, 2001, 10**9, True):
        _rejeita(sim._validar_caminhos, ruim)
        _rejeita(sim.monte_carlo, "tracking", 4.0, "base", ruim)
    assert [rc._validar_dias(n) for n in (1, 30, 366)] == [1, 30, 366]
    assert [sim._validar_caminhos(n) for n in (1, 20, 200, 2000)] == [1, 20, 200, 2000]


def test_forward_contagens_e_faixas():
    assert fe.TETOS_CLI == {"bootstrap": 10000, "iid": 5000, "seeds": 200}
    for args in ((0, 500, 20), (1000, -5, 20), (1000, 500, 0),
                 (10**9, 500, 20), (1000, 5001, 20), (1000, 500, 201)):
        _rejeita(fe._validar_contagens, *args)
    fe._validar_contagens(1000, 500, 20)      # padrao registrado
    fe._validar_contagens(10000, 5000, 200)   # tetos
    # Faixas reais registradas (parciais de 200) continuam validas.
    for ini in range(0, 1000, 200):
        fe._validar_faixa("bootstrap", ini, ini + 200, 1000, 500)
    fe._validar_faixa("iid", 400, 500, 1000, 500)
    total_adv = len(fe.cenarios_adversariais()) + 1
    fe._validar_faixa("adversarial", 0, total_adv, 1000, 500)
    for args in (("bootstrap", -100, 100, 1000, 500),
                 ("bootstrap", 1000, 2000, 1000, 500),
                 ("bootstrap", 200, 200, 1000, 500),
                 ("bootstrap", 300, 200, 1000, 500),
                 ("bootstrap", 50, 200, 1000, 500),
                 ("iid", 0, 501, 1000, 500),
                 ("adversarial", 0, total_adv + 1, 1000, 500),
                 ("outra", 0, 1, 1000, 500)):
        _rejeita(fe._validar_faixa, *args)


def test_cli_forward_verbo_exato_e_init_nao_apaga():
    """2026-12-18: verbo desconhecido avancava o forward, init por
    cima apagava o historico, lixo extra era aceito. So validacao;
    nenhum estado real e tocado (caminhos temporarios)."""
    import tempfile
    from pathlib import Path

    import nanocosm_forward as nf

    with tempfile.TemporaryDirectory() as tmp:
        existe = Path(tmp) / "estado.json"
        existe.write_text("{}")
        ausente = Path(tmp) / "novo.json"
        for argv in ([], ["advance"], ["status", "45500"],
                     ["Advance", "45500"], ["advance", "x"],
                     ["advance", "46100", "qualquer-coisa"],
                     ["advance", "46100", "substituir-estado"],
                     ["init", "46000", "confirmar-extremo"],
                     ["advance", "46100", "confirmar-extremo", "x"]):
            try:
                nf._validar_cli(argv, estado=existe)
            except ValueError:
                pass
            else:
                raise AssertionError(f"aceito indevidamente: {argv}")
        # init sobre estado existente: recusado sem token, possivel com.
        try:
            nf._validar_cli(["init", "46000"], estado=existe)
        except ValueError:
            pass
        else:
            raise AssertionError("init apagaria o historico em silencio")
        assert nf._validar_cli(["init", "46000", "substituir-estado"],
                               estado=existe) == ("init", 46000.0, False)
        assert nf._validar_cli(["init", "46000"],
                               estado=ausente) == ("init", 46000.0, False)
        assert nf._validar_cli(["advance", "46100"],
                               estado=existe) == ("advance", 46100.0, False)
        assert nf._validar_cli(
            ["advance", "46100", "confirmar-extremo"],
            estado=existe) == ("advance", 46100.0, True)
        assert existe.read_text() == "{}" and not ausente.exists()
