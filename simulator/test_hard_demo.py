"""Testes dos invariantes da demonstração hard_demo.py.

Rodam com pytest (python3 -m pytest test_hard_demo.py) e também sem ele:
python3 test_hard_demo.py executa as mesmas verificações e sai com
código 0/1 — porque o ambiente pode não ter pytest instalado.
"""

import subprocess
import sys
from pathlib import Path

from hard_demo import COBERTURA_MINIMA, Pool, run_demo

AQUI = Path(__file__).resolve().parent


def test_emissao_exige_cobertura_minima():
    pool = Pool()
    assert pool.depositar_e_emitir(btc=4.0, niv=100.0)
    assert abs(pool.cobertura - COBERTURA_MINIMA) < 1e-9
    # Abaixo de 400% é recusado e nada muda no livro.
    assert not Pool().depositar_e_emitir(btc=4.0, niv=100.01)
    antes = (pool.btc, pool.niv)
    assert not pool.depositar_e_emitir(btc=0.0, niv=1.0)
    assert (pool.btc, pool.niv) == antes


def test_vol_absorve_choque_antes_da_niv():
    pool = Pool()
    pool.depositar_e_emitir(btc=4.0, niv=100.0)
    for choque, vol_esperada in [(-0.25, 200.0), (-0.50, 100.0), (-0.75, 0.0)]:
        p = Pool()
        p.depositar_e_emitir(btc=4.0, niv=100.0)
        p.choque(choque)
        assert abs(p.valor_vol - vol_esperada) < 1e-9
        assert p.haircut_senior == 0.0  # até -75%, a NIV não perde nada
        assert p.conservacao_ok()
    pool.choque(-0.80)
    assert pool.valor_vol == 0.0
    assert abs(pool.haircut_senior - 0.20) < 1e-9


def test_resgate_paga_btc_e_conserva():
    pool = Pool()
    pool.depositar_e_emitir(btc=4.0, niv=100.0)
    pool.choque(-0.50)
    vol_antes = pool.valor_vol
    pago = pool.resgatar(25.0)
    assert abs(pago - 0.5) < 1e-9
    assert abs(pool.niv - 75.0) < 1e-9
    assert abs(pool.valor_vol - vol_antes) < 1e-9
    assert pool.conservacao_ok()
    # Resgate inválido levanta erro em vez de criar BTC do nada.
    for invalido in (0.0, -1.0, 1000.0):
        try:
            pool.resgatar(invalido)
        except ValueError:
            pass
        else:
            raise AssertionError(f"resgate de {invalido} devia ser recusado")


def test_resgate_com_haircut_paga_so_o_que_existe():
    pool = Pool()
    pool.depositar_e_emitir(btc=4.0, niv=100.0)
    pool.choque(-0.80)  # pool vale 80, crédito sênior 100, haircut 20%
    pago = pool.resgatar(100.0)
    assert abs(pago - 4.0) < 1e-9  # sai todo o BTC que existe, nem um sat a mais
    assert pool.btc == 0.0 and pool.niv == 0.0
    assert pool.conservacao_ok()


def test_demo_completa_passa_nos_criterios():
    resultado = run_demo()
    assert resultado["passou"], resultado["criterios"]
    assert set(resultado["criterios"]) == {"C1", "C2", "C3", "C4", "C5", "C6"}
    assert all(resultado["criterios"].values())


def test_demo_um_comando_do_zero():
    # Como você rodaria: um comando, sem estado prévio, saída com veredito.
    proc = subprocess.run(
        [sys.executable, "hard_demo.py"], cwd=AQUI,
        capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    assert "RESULTADO: PASSOU" in proc.stdout
    assert "REPROVOU" not in proc.stdout


if __name__ == "__main__":
    testes = [(nome, fn) for nome, fn in sorted(globals().items())
              if nome.startswith("test_") and callable(fn)]
    falhas = 0
    for nome, fn in testes:
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 - relatório simples p/ você
            falhas += 1
            print(f"FALHOU {nome}: {exc!r}")
        else:
            print(f"ok     {nome}")
    print(f"\n{len(testes) - falhas}/{len(testes)} testes passaram.")
    sys.exit(1 if falhas else 0)
