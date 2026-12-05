"""Análise de pares de amostras (SPA) de Dumitrescu, Wu e Wang (2003), detector alternativo do LSB.

Equação (18) do artigo com i = 0 e j = 30, sobre os pares 4-conectados da imagem (vizinhos
horizontais e verticais). Estima p = bits da mensagem / número de pixels, supondo inserção
espalhada; a decisão compara a estimativa com [deteccao].limiar_spa do config.
"""
import numpy as np


def pares(img):
    """Pares (u, v) de pixels vizinhos: todos os horizontais e depois todos os verticais."""
    I = img.astype(np.int64)
    u = np.concatenate([I[:, :-1].ravel(), I[:-1, :].ravel()])
    v = np.concatenate([I[:, 1:].ravel(), I[1:, :].ravel()])
    return u, v


def spa_carga(img, j=30):
    """Estimativa de p = bits da mensagem / número de pixels."""
    u, v = pares(img)
    d = np.abs(u - v)
    cm = np.abs((u >> 1) - (v >> 1))
    par_maior = (np.maximum(u, v) % 2) == 0
    C0, Cj1 = np.sum(cm == 0), np.sum(cm == j + 1)
    D0, D2j2 = np.sum(d == 0), np.sum(d == 2 * j + 2)
    impar = (d % 2 == 1) & (d <= 2 * j + 1)
    S = np.sum(impar & ~par_maior) - np.sum(impar & par_maior)
    a = (2 * C0 - Cj1) / 4
    b = -(2 * D0 - D2j2 + 2 * S) / 2
    return _menor_raiz(a, b, S)


def _menor_raiz(a, b, c):
    """Menor raiz de a·x² + b·x + c; sem raiz real, o vértice da parábola."""
    disc = b * b - 4 * a * c
    if disc < 0:
        return float(-b / (2 * a))
    r = np.sqrt(disc)
    return float(min((-b - r) / (2 * a), (-b + r) / (2 * a)))


def coeficientes_35(u, v):
    """x, y, k e |P| da equação (35) para pares ordenados (u, v): x conta os pares em que v é par
    e u < v ou v é ímpar e u > v; y, os casos opostos; k, os pares com u e v no mesmo par (2m, 2m+1)."""
    u, v = np.asarray(u, np.int64), np.asarray(v, np.int64)
    d, v_par = v - u, v % 2 == 0
    x = np.sum((v_par & (d > 0)) | (~v_par & (d < 0)))
    y = np.sum((v_par & (d < 0)) | (~v_par & (d > 0)))
    k = np.sum((u >> 1) == (v >> 1))
    return int(x), int(y), int(k), int(u.size)


def spa_carga_35(u, v):
    """Forma simplificada, equação (35): 2k·β² + 2(2x − |P|)·β + (y − x) = 0; carga = 2·menor raiz."""
    x, y, k, P = coeficientes_35(u, v)
    return 2 * _menor_raiz(2 * k, 2 * (2 * x - P), y - x)
