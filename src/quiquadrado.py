"""Detector qui-quadrado de Westfeld e Pfitzmann (Seção 3.5.3).

A amostra é a sequência elegível de cada técnica, na ordem de inserção (sequencia_lsb e
sequencia_dct). As janelas são frações dessa sequência: como a carga também é uma fração da
mesma sequência, as duas técnicas são avaliadas nas mesmas condições relativas.
Neste teste, p alto indica esteganografia.
"""
import numpy as np
from scipy.stats import chi2


def p_valor_janela(valores: np.ndarray) -> float:
    """Ataque em uma janela. Devolve nan se a janela tiver menos de duas categorias válidas."""
    v = valores.astype(np.int64)
    base = v.min() - (v.min() % 2)                 # começa num número par
    h = np.bincount(v - base)
    if h.size % 2:
        h = np.append(h, 0)
    pares, impares = h[0::2].astype(float), h[1::2].astype(float)
    esperado = (pares + impares) / 2
    ok = esperado >= 5                             # categorias válidas
    if ok.sum() < 2:
        return float("nan")
    estat = (((pares[ok] - esperado[ok]) ** 2) / esperado[ok]).sum()
    return float(chi2.sf(estat, ok.sum() - 1))     # p alto = pares equilibrados = indício


def p_max(sequencia: np.ndarray, passos: int = 100) -> float:
    """Maior p-valor entre janelas acumuladas de 1/passos, 2/passos, ..., 100% da sequência."""
    ps = []
    for k in range(1, passos + 1):
        n = len(sequencia) * k // passos
        if n > 0:
            p = p_valor_janela(sequencia[:n])
            if p == p:                             # descarta nan
                ps.append(p)
    return max(ps) if ps else float("nan")


def p_valor_janela_integral(sequencia: np.ndarray) -> float:
    """p-valor da janela de 100% (a sequência elegível inteira), igual à última janela de p_max."""
    return p_valor_janela(sequencia)
