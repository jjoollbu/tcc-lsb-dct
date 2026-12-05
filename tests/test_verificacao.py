"""Verificações independentes: cada peça conferida contra uma versão escrita direto da regra,
sem reaproveitar o código do projeto.

- LSB e DCT contra versões ingênuas com laços simples;
- a banda da DCT contra a tabela zigue-zague do padrão JPEG (ITU-T T.81, figura A.6);
- os coeficientes lidos pela jpeglib contra a imagem decodificada pelo Pillow (IDCT);
- a estego PNG relida por um leitor mínimo (zlib + filtros);
- o qui-quadrado contra a fórmula do artigo e um exemplo feito à mão.
"""
import struct
import zlib

import jpeglib
import numpy as np
import pytest
from PIL import Image
from scipy import fft
from scipy.special import gammaincc
from skimage import data

from dct import BANDA, capacidade_dct, esconder_dct, extrair_dct, sequencia_dct
from lsb import capacidade_lsb, esconder_lsb, extrair_lsb
from payload import gerar_fluxo, n_bytes, recortar
from quiquadrado import p_valor_janela

FRACOES = [0.01, 0.20, 1.00]

# Ordem zigue-zague do padrão JPEG: posição k da sequência → índice 8·i + j no bloco natural.
ZIGUEZAGUE = [
    0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5,
    12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28,
    35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51,
    58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63,
]
BANDA_PADRAO = [divmod(k, 8) for k in ZIGUEZAGUE if 4 <= sum(divmod(k, 8)) <= 7]


@pytest.fixture(scope="module")
def capa():
    return data.camera()


@pytest.fixture(scope="module")
def arq_jpeg(capa, tmp_path_factory):
    f = tmp_path_factory.mktemp("v") / "c.jpg"
    jpeglib.from_spatial(capa[..., None]).write_spatial(str(f), qt=95)
    return f


@pytest.fixture(scope="module")
def Y(arq_jpeg):
    return jpeglib.read_dct(str(arq_jpeg)).Y


@pytest.fixture(scope="module")
def fluxo():
    return gerar_fluxo(2026)


def _bits(payload):
    """Bits de cada byte, do mais para o menos significativo."""
    return [(b >> (7 - k)) & 1 for b in payload for k in range(8)]


# --- LSB ingênuo -----------------------------------------------------------

def lsb_ingenuo(capa, payload):
    pixels = [int(x) for x in capa.ravel()]
    for k, bit in enumerate(_bits(payload)):
        pixels[k] = (pixels[k] - pixels[k] % 2) + bit      # zera o último bit e soma o bit
    return np.array(pixels, np.uint8).reshape(capa.shape)


def lsb_extrair_ingenuo(estego, n):
    pixels = estego.ravel()
    saida = bytearray()
    for b in range(n):
        byte = 0
        for k in range(8):
            byte = byte * 2 + int(pixels[8 * b + k]) % 2
        saida.append(byte)
    return bytes(saida)


@pytest.mark.parametrize("fracao", FRACOES)
def test_lsb_igual_ao_ingenuo(capa, fluxo, fracao):
    n = n_bytes(fracao, capacidade_lsb(capa)); pl = recortar(fluxo, n)
    estego = esconder_lsb(capa, pl)
    assert np.array_equal(estego, lsb_ingenuo(capa, pl))
    assert extrair_lsb(estego, n) == lsb_extrair_ingenuo(estego, n) == pl


# --- DCT ingênua -----------------------------------------------------------

def _posicoes_ingenuas(Y):
    """(bloco_v, bloco_h, i, j) elegíveis: blocos em varredura, banda em zigue-zague, sem 0 e 1."""
    for bv in range(Y.shape[0]):
        for bh in range(Y.shape[1]):
            for i, j in BANDA_PADRAO:
                c = int(Y[bv, bh, i, j])
                if c != 0 and c != 1:
                    yield bv, bh, i, j


def dct_ingenua(Y, payload):
    saida = Y.copy()
    bits = _bits(payload)
    for k, (bv, bh, i, j) in enumerate(_posicoes_ingenuas(Y)):
        if k == len(bits):
            break
        c = int(Y[bv, bh, i, j])
        par = 2 * (c // 2)                 # par (2k, 2k+1) que contém c, também para negativos
        saida[bv, bh, i, j] = par + bits[k]
    return saida


def dct_extrair_ingenua(S, n):
    bits = [int(S[p]) % 2 for _, p in zip(range(8 * n), _posicoes_ingenuas(S))]
    return bytes(int("".join(map(str, bits[8 * b: 8 * b + 8])), 2) for b in range(n))


@pytest.mark.parametrize("fracao", FRACOES)
def test_dct_igual_a_ingenua(Y, fluxo, fracao):
    n = n_bytes(fracao, capacidade_dct(Y)); pl = recortar(fluxo, n)
    S = esconder_dct(Y, pl)
    assert np.array_equal(S, dct_ingenua(Y, pl))
    assert extrair_dct(S, n) == dct_extrair_ingenua(S, n) == pl


def test_par_dos_negativos():
    """A regra troca dentro de (2k, 2k+1): −4 ↔ −3, −2 ↔ −1, 2 ↔ 3."""
    oito = tuple(np.array(BANDA[:8]).T)          # um byte ocupa as 8 primeiras posições da banda
    for c, bit, esperado in [(-4, 1, -3), (-3, 0, -4), (-2, 1, -1), (-1, 0, -2), (2, 1, 3), (3, 0, 2)]:
        Y = np.zeros((1, 1, 8, 8), np.int16)
        Y[0, 0][oito] = c
        pl = bytes([0xFF * bit])
        assert (esconder_dct(Y, pl)[0, 0][oito] == esperado).all()
        assert (dct_ingenua(Y, pl)[0, 0][oito] == esperado).all()


def test_banda_igual_a_tabela_ziguezague():
    assert len(BANDA_PADRAO) == 26
    assert [tuple(p) for p in BANDA] == BANDA_PADRAO


# --- coeficientes da jpeglib × Pillow -------------------------------------

def _idct(Y, qt):
    blocos = fft.idctn(Y * qt, axes=(-2, -1), norm="ortho") + 128
    bv, bh = Y.shape[:2]
    return np.clip(np.round(blocos), 0, 255).transpose(0, 2, 1, 3).reshape(8 * bv, 8 * bh)


def test_idct_reproduz_pillow(arq_jpeg):
    jpg = jpeglib.read_dct(str(arq_jpeg))
    qt = jpg.qt[jpg.quant_tbl_no[0]]
    pillow = np.array(Image.open(arq_jpeg)).astype(int)
    assert np.abs(_idct(jpg.Y, qt) - pillow).max() <= 1
    assert np.abs(_idct(jpg.Y.swapaxes(-1, -2), qt) - pillow).max() > 1     # bloco transposto falha


# --- leitor de PNG mínimo --------------------------------------------------

def ler_png_cinza(caminho):
    """PNG em tons de cinza, 8 bits, sem entrelaçamento: só zlib e os cinco filtros."""
    dados = caminho.read_bytes()
    assert dados[:8] == b"\x89PNG\r\n\x1a\n"
    pos, idat = 8, b""
    while pos < len(dados):
        tam, tipo = struct.unpack(">I4s", dados[pos:pos + 8])
        corpo = dados[pos + 8:pos + 8 + tam]
        if tipo == b"IHDR":
            larg, alt, prof, cor, _, _, entrelacado = struct.unpack(">IIBBBBB", corpo)
            assert (prof, cor, entrelacado) == (8, 0, 0)
        elif tipo == b"IDAT":
            idat += corpo
        pos += 12 + tam
    bruto = zlib.decompress(idat)
    linhas, anterior = [], [0] * larg
    for r in range(alt):
        filtro = bruto[r * (larg + 1)]
        linha = list(bruto[r * (larg + 1) + 1:(r + 1) * (larg + 1)])
        for x in range(larg):
            a = linha[x - 1] if x else 0
            b = anterior[x]
            c = anterior[x - 1] if x else 0
            if filtro == 1:
                linha[x] = (linha[x] + a) % 256
            elif filtro == 2:
                linha[x] = (linha[x] + b) % 256
            elif filtro == 3:
                linha[x] = (linha[x] + (a + b) // 2) % 256
            elif filtro == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                linha[x] = (linha[x] + pred) % 256
        linhas.append(linha)
        anterior = linha
    return np.array(linhas, np.uint8)


def test_png_relido_por_leitor_minimo(capa, fluxo, tmp_path):
    estego = esconder_lsb(capa, recortar(fluxo, n_bytes(1.0, capacidade_lsb(capa))))
    arq = tmp_path / "e.png"
    Image.fromarray(estego).save(arq, compress_level=6)        # como na coleta
    assert np.array_equal(ler_png_cinza(arq), estego)


# --- qui-quadrado ----------------------------------------------------------

def p_artigo(valores):
    """Westfeld e Pfitzmann (1999): pares de valores (2k, 2k+1), n*_k = média do par, observado o
    valor par, χ² = Σ (n_2k − n*_k)² / n*_k nas categorias com n*_k ≥ 5 e
    p = 1 − ∫₀^χ² e^(−x/2) x^((g−2)/2) dx / (2^(g/2) Γ(g/2)), com g = categorias − 1."""
    contagem = {}
    for v in valores:
        contagem[int(v)] = contagem.get(int(v), 0) + 1
    pares = {2 * (v // 2) for v in contagem}
    chi2 = categorias = 0
    for k in pares:
        par, impar = contagem.get(k, 0), contagem.get(k + 1, 0)
        esperado = (par + impar) / 2
        if esperado >= 5:
            chi2 += (par - esperado) ** 2 / esperado
            categorias += 1
    g = categorias - 1
    return float(gammaincc(g / 2, chi2 / 2))


@pytest.mark.parametrize("caso", ["capa", "lsb_100", "dct", "dct_20"])
def test_quiquadrado_igual_ao_artigo(capa, Y, fluxo, caso):
    seq = {
        "capa": lambda: capa.ravel(),
        "lsb_100": lambda: esconder_lsb(capa, recortar(fluxo, n_bytes(1.0, capacidade_lsb(capa)))).ravel(),
        "dct": lambda: sequencia_dct(Y),
        "dct_20": lambda: sequencia_dct(esconder_dct(Y, recortar(fluxo, n_bytes(0.2, capacidade_dct(Y))))),
    }[caso]()
    assert abs(p_valor_janela(seq) - p_artigo(seq)) < 1e-12


def test_quiquadrado_exemplo_a_mao():
    """Pares (−4, −3): 10 e 30; (−2, −1): 20 e 20; (2, 3): 25 e 15. Esperado 20 em cada par:
    χ² = 100/20 + 0/20 + 25/20 = 6,25, com 3 − 1 = 2 graus de liberdade → p = e^(−6,25/2)."""
    seq = np.repeat([-4, -3, -2, -1, 2, 3], [10, 30, 20, 20, 25, 15])
    esperado = float(np.exp(-6.25 / 2))
    assert abs(p_valor_janela(seq) - esperado) < 1e-12
    assert abs(p_artigo(seq) - esperado) < 1e-12
