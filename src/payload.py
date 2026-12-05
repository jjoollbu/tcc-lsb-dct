"""Artefato simulado e inerte (Seção 3.4.2).

Um único fluxo de bytes pseudoaleatórios é gerado com a semente do config. Cada execução usa os
primeiros n bytes desse fluxo, então o conteúdo é o mesmo nas duas técnicas e só muda o tamanho.
"""
import hashlib
from fractions import Fraction

from sementes import fluxos

TAMANHO_FLUXO = 512 * 512 // 8      # capacidade LSB de uma imagem 512×512 (maior carga possível)


def gerar_fluxo(semente: int) -> bytes:
    return fluxos(semente)["payload"].integers(0, 256, TAMANHO_FLUXO, dtype="uint8").tobytes()


def n_bytes(fracao: float, capacidade_bits: int) -> int:
    """piso(fração × capacidade / 8), em aritmética exata para não errar por arredondamento."""
    return int(Fraction(str(fracao)) * capacidade_bits // 8)


def recortar(fluxo: bytes, n: int) -> bytes:
    if n > len(fluxo):
        raise ValueError(f"pedido de {n} bytes maior que o fluxo ({len(fluxo)} bytes)")
    return fluxo[:n]


def sha256(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()
