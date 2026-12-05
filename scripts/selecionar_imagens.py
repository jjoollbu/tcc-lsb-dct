"""Sorteia as imagens do estudo a partir da BOSSBase 1.01 (Seção 3.4.3). Roda uma vez só.

Calcula textura (gradiente de Sobel) e capacidade DCT das 10.000 imagens, separa os quintis de
textura 1, 3 e 5 (categorias baixa, média e alta) e sorteia 30 imagens de experimento e
10 de piloto em cada um. Grava dataset/todas_imagens.csv e dataset/selecao.csv.
Com a mesma base e a mesma semente, o selecao.csv sai idêntico ao versionado.
Uso: python scripts/selecionar_imagens.py   (com a BOSSBase em dataset/imagens/)
"""
import hashlib
import pathlib
import sys
import tempfile

import jpeglib
import numpy as np
import pandas as pd
from PIL import Image
from skimage.filters import sobel

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from config import carregar    # noqa: E402
from dct import capacidade_dct  # noqa: E402
from sementes import fluxos     # noqa: E402

cfg = carregar()
ORIGEM = RAIZ / "dataset/imagens"
MINIMO_BITS = 17_301            # critério de elegibilidade usado no sorteio publicado
POR_CATEGORIA, PILOTO = 30, 10
QF = cfg["dct"]["qualidade_jpeg"]
rng = fluxos(cfg["semente"])["sorteio"]

linhas = []
with tempfile.TemporaryDirectory() as tmp:
    for f in sorted(ORIGEM.glob("*.pgm")):
        img = np.array(Image.open(f))
        assert img.shape == (512, 512) and img.dtype == np.uint8, f
        jpeglib.from_spatial(img[..., None]).write_spatial(f"{tmp}/t.jpg", qt=QF)
        linhas.append({
            "id": f.stem,
            "gradiente": float(sobel(img / 255.0).mean()),
            "capacidade_dct_bits": capacidade_dct(jpeglib.read_dct(f"{tmp}/t.jpg").Y),
            "sha256_original": hashlib.sha256(f.read_bytes()).hexdigest(),
        })
df = pd.DataFrame(linhas)
df["quintil"] = pd.qcut(df["gradiente"], 5, labels=[1, 2, 3, 4, 5]).astype(int)
df["elegivel"] = df["capacidade_dct_bits"] >= MINIMO_BITS
df.to_csv(RAIZ / "dataset/todas_imagens.csv", index=False, lineterminator="\n")

sorteio = []
for quintil, categoria in [(1, "baixa"), (3, "media"), (5, "alta")]:
    cand = df[(df.quintil == quintil) & df.elegivel].sort_values("id")
    print(f"quintil {quintil}: {len(cand)} elegíveis de {(df.quintil == quintil).sum()}")
    escolhidas = rng.choice(cand["id"].to_numpy(), POR_CATEGORIA + PILOTO, replace=False)
    for k, img_id in enumerate(escolhidas):
        sorteio.append({"id": img_id, "categoria": categoria,
                        "uso": "experimento" if k < POR_CATEGORIA else "piloto"})
sel = pd.DataFrame(sorteio).merge(df, on="id")
sel.to_csv(RAIZ / "dataset/selecao.csv", index=False, lineterminator="\n")
print(len(sel), "imagens sorteadas")
