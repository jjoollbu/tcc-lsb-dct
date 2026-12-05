"""Detectores nas capas sem payload, para medir falsos positivos (Seção 3.5.3).

Cada formato usa o detector da sua técnica (deteccao.py): SPA nas capas PNG (LSB) e
qui-quadrado, com as mesmas janelas da coleta, nas capas JPEG (DCT).
Grava results/<modo>/limpas.csv.
"""
import jpeglib
import numpy as np
import pandas as pd
from PIL import Image

from coleta import imagens_do_modo
from dct import sequencia_dct
from deteccao import detector
from quiquadrado import p_max, p_valor_janela_integral
from spa import spa_carga


def analisar_limpas(cfg, modo):
    passos = cfg["detector"]["passos_janela"]
    linhas = []
    for r in imagens_do_modo(cfg, modo).itertuples():
        png = np.array(Image.open(cfg["caminhos"]["capas_png"] / f"{r.id}.png"))
        seq = sequencia_dct(jpeglib.read_dct(str(cfg["caminhos"]["capas_jpeg"] / f"{r.id}.jpg")).Y)
        base = {"id": r.id, "categoria": r.categoria}
        linhas.append({**base, "tecnica": "lsb", "p_max": None, "p_valor_janela_integral": None,
                       "spa_carga": spa_carga(png)})
        linhas.append({**base, "tecnica": "dct", "p_max": p_max(seq, passos),
                       "p_valor_janela_integral": p_valor_janela_integral(seq), "spa_carga": None})
    df = pd.DataFrame(linhas)
    def acusada(linha):
        det = detector(cfg, linha.tecnica)
        return bool(det["acusa"](linha[det["score"]]))
    df["falso_positivo"] = df.apply(acusada, axis=1)
    saida = cfg["caminhos"]["resultados"] / modo; saida.mkdir(parents=True, exist_ok=True)
    df.to_csv(saida / "limpas.csv", index=False, lineterminator="\n")
    print(df.groupby("tecnica").falso_positivo.agg(["sum", "count"]).to_string())
