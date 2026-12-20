"""Roda toda a suíte de testes com um comando só, sem pytest.

Uso (de qualquer pasta):
    python3 simulator/run_tests.py

Por que este arquivo existe: os testes são funções ``test_*`` simples
(estilo pytest), mas o pytest não vem com o Python e pode não estar
instalado na máquina — o comando documentado antigo quebrava, e rodar um
arquivo de teste direto já foi vácuo (exit 0 sem executar assert nenhum).
Este runner usa só a biblioteca padrão (os testes do forward emulado
importam numpy): importa explicitamente os módulos
de teste, executa cada função ``test_*``, imprime a contagem e sai com
código 1 se qualquer teste falhar — ou se nenhum teste for encontrado,
para nunca mais haver "passou" vazio.

Módulos novos de teste entram na lista MODULOS abaixo.
"""

import importlib
import sys
import time
import traceback
from pathlib import Path

# Garante que os módulos irmãos (simulator, hard_demo, test_*) sejam
# encontrados mesmo rodando de outra pasta.
sys.path.insert(0, str(Path(__file__).resolve().parent))

MODULOS = ["test_simulator", "test_hard_demo", "test_hard_fixes",
           "test_alarm_panel", "test_params_migration",
           "test_nanocosm_bankruptcy", "test_forward_emulado",
           "test_vol_series", "test_leitura_forward",
           "test_preco_hostil", "test_estado_hostil",
           "test_auditor_hostil", "test_cli_hostil",
           "test_repro_runner"]
MODULOS_UNITTEST = ["test_alarm_option_a"]  # classes unittest.TestCase


def coletar(modulos):
    """[(nome_qualificado, função)] de todos os test_* dos módulos."""
    testes = []
    for modulo in modulos:
        for nome in sorted(dir(modulo)):
            if nome.startswith("test_"):
                fn = getattr(modulo, nome)
                if callable(fn):
                    testes.append((f"{modulo.__name__}.{nome}", fn))
    return testes


def rodar(modulos):
    """Executa os testes; devolve (passaram, total). Imprime cada um."""
    testes = coletar(modulos)
    passaram = 0
    for nome, fn in testes:
        try:
            fn()
        except Exception:
            print(f"REPROVOU {nome}")
            traceback.print_exc()
        else:
            passaram += 1
            print(f"PASSOU   {nome}")
    return passaram, len(testes)


def main():
    inicio = time.perf_counter()
    try:
        modulos = [importlib.import_module(nome) for nome in MODULOS]
    except Exception:
        print("REPROVOU importação dos módulos de teste:")
        traceback.print_exc()
        return 1
    passaram, total = rodar(modulos)
    # Suites unittest (ex.: alarme opcao A) no mesmo comando/contagem.
    import io, unittest
    for nome in MODULOS_UNITTEST:
        suite = unittest.defaultTestLoader.loadTestsFromName(nome)
        resultado = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
        total += resultado.testsRun
        passaram += resultado.testsRun - len(resultado.failures) - len(resultado.errors)
        estado = "PASSOU  " if resultado.wasSuccessful() else "REPROVOU"
        print(f"{estado} {nome} ({resultado.testsRun} testes unittest)")
        if not resultado.wasSuccessful():
            for _, tb in resultado.failures + resultado.errors:
                print(tb)
    duracao = time.perf_counter() - inicio
    print(f"\n{passaram}/{total} testes passaram em {duracao:.2f}s")
    if total == 0:
        print("REPROVOU nenhum teste encontrado — suíte vazia não é aprovação.")
        return 1
    return 0 if passaram == total else 1


if __name__ == "__main__":
    sys.exit(main())
