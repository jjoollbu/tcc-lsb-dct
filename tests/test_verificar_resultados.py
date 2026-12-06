"""Funções do script de verificação, que recalcula as tabelas sem importar src/."""
import importlib.util
import pathlib

from scipy import stats

_CAMINHO = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "verificar_resultados.py"
_spec = importlib.util.spec_from_file_location("verificar_resultados", _CAMINHO)
verificar = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(verificar)


def test_le_numeros_no_formato_das_tabelas():
    assert verificar.numeros("1.008 [906; 1.189]") == [(1008.0, 0), (906.0, 0), (1189.0, 0)]
    assert verificar.numeros("[19,2; 51,2]%") == [(19.2, 1), (51.2, 1)]
    assert verificar.numeros("0,0050 [0,0049; 0,0050]")[0] == (0.005, 4)


def test_wilson_pela_formula_igual_ao_scipy():
    for k, n in ((0, 90), (7, 30), (30, 30), (45, 90)):
        ic = stats.binomtest(k, n).proportion_ci(method="wilson")
        lo, hi = verificar.wilson(k, n)
        assert abs(lo - ic.low) < 1e-9 and abs(hi - ic.high) < 1e-9


def test_auc_mann_whitney_com_empates():
    assert verificar.auc_mw([0.9, 0.8], [0.1, 0.2]) == 1.0
    assert verificar.auc_mw([0.5, 0.5], [0.5]) == 0.5
