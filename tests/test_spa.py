"""Testes da SPA (Dumitrescu; Wu; Wang, 2003) com as 12 imagens da scikit-image.

Cinco já são 512 × 512 em tons de cinza; as sete coloridas são convertidas para cinza e
redimensionadas para 512 × 512.
"""
import numpy as np
import pytest
from skimage import color, data, transform

from lsb import capacidade_lsb, esconder_lsb
from payload import gerar_fluxo, n_bytes, recortar
from spa import coeficientes_35, pares, spa_carga, spa_carga_35

CINZA = ["camera", "moon", "brick", "grass", "gravel"]
COLORIDAS = ["astronaut", "chelsea", "coffee", "rocket", "hubble_deep_field",
             "immunohistochemistry", "retina"]


def _cinza_512(nome):
    img = getattr(data, nome)()
    if nome in CINZA:
        return img
    g = transform.resize(color.rgb2gray(img), (512, 512), anti_aliasing=True)
    return np.clip(np.round(g * 255), 0, 255).astype(np.uint8)


@pytest.fixture(scope="module")
def imagens():
    imgs = {nome: _cinza_512(nome) for nome in CINZA + COLORIDAS}
    assert len(imgs) == 12 and all(i.shape == (512, 512) and i.dtype == np.uint8 for i in imgs.values())
    return imgs


def _espalhada(img, p, rng):
    """Inserção LSB em p·N pixels sorteados, com bits aleatórios (p = bits / pixels)."""
    x = img.ravel().copy()
    k = int(round(p * x.size))
    idx = rng.choice(x.size, k, replace=False)
    x[idx] = (x[idx] & 0xFE) | rng.integers(0, 2, k, dtype=np.uint8)
    return x.reshape(img.shape)


@pytest.mark.parametrize("p", [0.03, 0.05, 0.10, 0.15, 0.20])
def test_erro_medio_insercao_espalhada(imagens, p):
    """O artigo relata erro médio de 0,023; a validação deu de 0,010 a 0,015."""
    rng = np.random.default_rng(2026)
    erros = [abs(spa_carga(_espalhada(img, p, rng)) - p) for img in imagens.values()]
    assert np.mean(erros) < 0.03


def test_insercao_sequencial_20(imagens):
    fluxo = gerar_fluxo(2026)
    est = [spa_carga(esconder_lsb(img, recortar(fluxo, n_bytes(0.20, capacidade_lsb(img)))))
           for img in imagens.values()]
    assert 0.14 <= np.median(est) <= 0.26


def test_camera_sem_insercao(imagens):
    assert spa_carga(imagens["camera"]) < 0.03


def test_pares_4_conectados():
    img = np.arange(12).reshape(3, 4)
    u, v = pares(img)
    assert u.size == 3 * 3 + 2 * 4
    assert set(v - u) == {1, 4}


@pytest.mark.parametrize("nome", ["camera", "grass", "astronaut"])
def test_equacao_35_pares_verticais(imagens, nome):
    I = imagens[nome].astype(np.int64)
    r, s = I[:-1, :], I[1:, :]
    x = np.sum(((s % 2 == 0) & (r < s)) | ((s % 2 == 1) & (r > s)))
    y = np.sum(((s % 2 == 0) & (r > s)) | ((s % 2 == 1) & (r < s)))
    k = np.sum((r >> 1) == (s >> 1))
    P = r.size
    # 2k·β² + 2(2x − |P|)·β + (y − x) = 0; carga = 2·menor raiz
    a, b, c = 2 * k, 2 * (2 * x - P), y - x
    raiz = np.sqrt(b * b - 4 * a * c)
    referencia = 2 * float(min((-b - raiz) / (2 * a), (-b + raiz) / (2 * a)))

    u, v = r.ravel(), s.ravel()
    assert coeficientes_35(u, v) == (x, y, k, P)
    assert spa_carga_35(u, v) == referencia
