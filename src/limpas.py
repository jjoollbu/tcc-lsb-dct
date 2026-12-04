"""Detector nas capas sem payload, para medir falsos positivos (Seção 3.5.3).

Usa a mesma sequência e as mesmas janelas da coleta. Grava results/<modo>/limpas.csv.
"""
import jpeglib
import numpy as np
import pandas as pd
from PIL import Image

from coleta import imagens_do_modo
from dct import sequencia_dct
from lsb import sequencia_lsb
from quiquadrado import p_max


def analisar_limpas(cfg, modo):
    passos, limiar = cfg["detector"]["passos_janela"], cfg["detector"]["limiar"]
    linhas = []
    for r in imagens_do_modo(cfg, modo).itertuples():
        png = np.array(Image.open(cfg["caminhos"]["capas_png"] / f"{r.id}.png"))
        Y = jpeglib.read_dct(str(cfg["caminhos"]["capas_jpeg"] / f"{r.id}.jpg")).Y
        linhas += [{"id": r.id, "categoria": r.categoria, "tecnica": "lsb",
                    "p_max": p_max(sequencia_lsb(png), passos)},
                   {"id": r.id, "categoria": r.categoria, "tecnica": "dct",
                    "p_max": p_max(sequencia_dct(Y), passos)}]
    df = pd.DataFrame(linhas)
    df["falso_positivo"] = df.p_max >= limiar
    saida = cfg["caminhos"]["resultados"] / modo; saida.mkdir(parents=True, exist_ok=True)
    df.to_csv(saida / "limpas.csv", index=False, lineterminator="\n")
    print(df.groupby("tecnica").falso_positivo.agg(["sum", "count"]).to_string())
