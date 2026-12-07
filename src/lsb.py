"""LSB: esconder, extrair e capacidade (Seção 3.5.1).

Recebe e devolve o array de pixels em tons de cinza (uint8), sem tocar o disco, para o
cronômetro medir só o algoritmo. A estego é gravada em PNG pelo coleta.py.
"""
import numpy as np


def capacidade_lsb(capa: np.ndarray) -> int:
    """Um bit por pixel."""
    return int(capa.size)


def esconder_lsb(capa: np.ndarray, payload: bytes) -> np.ndarray:
    """Grava os bits do payload no último bit dos pixels, em ordem de varredura."""
    bits = np.unpackbits(np.frombuffer(payload, dtype=np.uint8))
    plano = capa.ravel()
    if bits.size > plano.size:
        raise ValueError(f"payload ({bits.size} bits) maior que a capacidade ({plano.size} bits)")
    estego = plano.copy()
    estego[:bits.size] = (estego[:bits.size] & 0xFE) | bits
    return estego.reshape(capa.shape)


def extrair_lsb(estego: np.ndarray, n_bytes: int) -> bytes:
    bits = estego.ravel()[: n_bytes * 8] & 1
    return np.packbits(bits).tobytes()


def sequencia_lsb(imagem: np.ndarray) -> np.ndarray:
    """Valores na ordem em que o LSB escreve. Os detectores atuais não usam: o LSB é avaliado
    pela SPA sobre a imagem inteira (src/spa.py)."""
    return imagem.ravel()
