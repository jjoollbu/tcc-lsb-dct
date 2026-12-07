"""Fluxos pseudoaleatórios independentes derivados da semente mestra (Seções 3.3 e 3.6.4).

A ordem dos fluxos é fixa: mudar a ordem muda o sorteio das imagens já publicado em
dataset/selecao.csv.
"""
import numpy as np

NOMES = ("payload", "sorteio", "ordem", "reserva")


def fluxos(semente: int) -> dict:
    return {nome: np.random.default_rng(s)
            for nome, s in zip(NOMES, np.random.SeedSequence(semente).spawn(len(NOMES)))}
