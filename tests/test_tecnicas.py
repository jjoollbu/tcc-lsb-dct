"""Testes das duas técnicas, do payload e da medição de memória.

Usam uma imagem de exemplo da scikit-image (512×512, tons de cinza), então rodam sem a BOSSBase.
"""
import sys

import jpeglib
import numpy as np
import pytest
from PIL import Image
from skimage import data

from custo import medir_memoria_processo
from dct import BANDA, capacidade_dct, coeficientes_banda, esconder_dct, extrair_dct, sequencia_dct
from lsb import capacidade_lsb, esconder_lsb, extrair_lsb
from payload import TAMANHO_FLUXO, gerar_fluxo, n_bytes, recortar, sha256
from config import carregar
from quiquadrado import p_max, p_valor_janela, p_valor_janela_integral

FRACOES = [0.01, 0.05, 0.20, 1.00]
SHA_FLUXO_2026 = "c52e2e46175a8f12c4f2c2c88f0da79081c68f1ca6fc3e6f5f5362486c221f91"


@pytest.fixture(scope="module")
def capa():
    return data.camera()


@pytest.fixture(scope="module")
def arq_jpeg(capa, tmp_path_factory):
    f = tmp_path_factory.mktemp("j") / "c.jpg"
    jpeglib.from_spatial(capa[..., None]).write_spatial(str(f), qt=95)
    return f


@pytest.fixture(scope="module")
def Y(arq_jpeg):
    return jpeglib.read_dct(str(arq_jpeg)).Y


@pytest.fixture(scope="module")
def fluxo():
    return gerar_fluxo(2026)


# --- payload ---------------------------------------------------------------

def test_fluxo_reprodutivel(fluxo):
    assert len(fluxo) == TAMANHO_FLUXO and sha256(fluxo) == SHA_FLUXO_2026


def test_n_bytes_arredonda_para_baixo():
    assert n_bytes(0.03, 262_144) == 983
    assert n_bytes(0.20, 262_144) == 6553
    assert n_bytes(1.00, 17_386) == 2173


def test_prefixo_igual_entre_tecnicas(fluxo):
    assert recortar(fluxo, 100) == recortar(fluxo, 5000)[:100]


# --- LSB -------------------------------------------------------------------

@pytest.mark.parametrize("fracao", FRACOES)
def test_ida_e_volta_lsb(capa, fluxo, fracao):
    n = n_bytes(fracao, capacidade_lsb(capa)); pl = recortar(fluxo, n)
    assert extrair_lsb(esconder_lsb(capa, pl), n) == pl


@pytest.mark.parametrize("fracao", FRACOES)
def test_alteracao_minima_lsb(capa, fluxo, fracao):
    n = n_bytes(fracao, capacidade_lsb(capa)); pl = recortar(fluxo, n)
    d = esconder_lsb(capa, pl).astype(int).ravel() - capa.astype(int).ravel()
    assert np.abs(d).max() <= 1 and not d[n * 8:].any()


# --- DCT -------------------------------------------------------------------

@pytest.mark.parametrize("fracao", FRACOES)
def test_ida_e_volta_dct(Y, fluxo, fracao):
    n = n_bytes(fracao, capacidade_dct(Y)); pl = recortar(fluxo, n)
    assert extrair_dct(esconder_dct(Y, pl), n) == pl


@pytest.mark.parametrize("fracao", FRACOES)
def test_alteracao_minima_dct(Y, fluxo, fracao):
    n = n_bytes(fracao, capacidade_dct(Y)); pl = recortar(fluxo, n)
    S = esconder_dct(Y, pl)
    fora = np.ones((8, 8), bool)
    for i, j in BANDA:
        fora[i, j] = False
    assert (S.reshape(-1, 8, 8)[:, fora] == Y.reshape(-1, 8, 8)[:, fora]).all()
    d = coeficientes_banda(S).astype(int) - coeficientes_banda(Y).astype(int)
    assert np.abs(d).max() <= 1 and not np.isin(coeficientes_banda(Y)[d != 0], [0, 1]).any()


def test_dct_preserva_posicoes_elegiveis(Y, fluxo):
    """A capacidade da estego é a mesma da capa, então o extrator e o detector leem as mesmas posições."""
    S = esconder_dct(Y, recortar(fluxo, n_bytes(1.0, capacidade_dct(Y))))
    assert capacidade_dct(S) == capacidade_dct(Y)
    assert sequencia_dct(S).size == sequencia_dct(Y).size


def test_capacidade(capa, Y):
    with pytest.raises(ValueError):
        esconder_lsb(capa, bytes(capa.size // 8 + 1))
    with pytest.raises(ValueError):
        esconder_dct(Y, bytes(capacidade_dct(Y) // 8 + 1))


# --- detector --------------------------------------------------------------

def test_detector_acusa_insercao_total(capa, fluxo):
    estego = esconder_lsb(capa, recortar(fluxo, n_bytes(1.0, capacidade_lsb(capa))))
    assert p_max(estego.ravel()) > 0.95


@pytest.fixture(scope="module")
def estego_20(capa, fluxo):
    """20% da capacidade inserida em sequência no LSB."""
    return esconder_lsb(capa, recortar(fluxo, n_bytes(0.20, capacidade_lsb(capa))))


def _ultima_janela(seq, passos=100):
    """Janela k = passos da varredura de p_max, com o mesmo corte de p_max."""
    k = passos
    return p_valor_janela(seq[: len(seq) * k // passos])


def test_janela_integral_igual_a_ultima_janela(capa, estego_20, Y):
    for seq in (capa.ravel(), estego_20.ravel(), sequencia_dct(Y)):
        assert p_valor_janela_integral(seq) == _ultima_janela(seq)


def test_p_max_nao_menor_que_janela_integral(capa, estego_20, Y, fluxo):
    S = esconder_dct(Y, recortar(fluxo, n_bytes(0.20, capacidade_dct(Y))))
    for seq in (capa.ravel(), estego_20.ravel(), sequencia_dct(Y), sequencia_dct(S)):
        assert p_max(seq) >= p_valor_janela_integral(seq)


def test_carga_parcial_sequencial_lsb(estego_20):
    """Com 20% em sequência, o começo da sequência denuncia a carga e a janela inteira não."""
    seq = estego_20.ravel()
    assert p_max(seq) >= 0.99
    assert p_valor_janela_integral(seq) < 0.05


def test_menor_taxa_cabe_na_menor_janela():
    cfg = carregar()
    assert min(cfg["taxas"].values()) >= 1 / cfg["detector"]["passos_janela"]


# --- memória do processo ---------------------------------------------------

@pytest.mark.parametrize("tecnica", ["lsb", "dct"])
def test_memoria_processo(capa, arq_jpeg, tmp_path, tecnica):
    if tecnica == "lsb":
        arq = tmp_path / "c.png"; Image.fromarray(capa).save(arq)
    else:
        arq = arq_jpeg
    m = medir_memoria_processo(tecnica, "esconder", arq, 32_768 if tecnica == "lsb" else 1000,
                               2026, vezes=1)[0]
    assert set(m) == {"rss_base", "pico"}
    if sys.platform.startswith("linux"):
        assert m["pico"] >= m["rss_base"] * 0.99 > 0
        assert m["pico"] - m["rss_base"] < 64 * 2**20     # acréscimo plausível, sem herdar o pico da importação
