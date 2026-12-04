"""Gera as capas PNG e JPEG das imagens sorteadas e o dataset/manifest.csv. Roda uma vez só.

PNG com Pillow (compress_level=6) e JPEG com jpeglib/libjpeg na qualidade do config.
Uso: python scripts/preparar_capas.py   (com a BOSSBase em dataset/imagens/)
"""
import hashlib
import pathlib
import sys

import jpeglib
import numpy as np
import pandas as pd
from PIL import Image

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from config import carregar  # noqa: E402

cfg = carregar()
sel = pd.read_csv(RAIZ / "dataset/selecao.csv", dtype={"id": str})
png_dir, jpg_dir = cfg["caminhos"]["capas_png"], cfg["caminhos"]["capas_jpeg"]
png_dir.mkdir(parents=True, exist_ok=True); jpg_dir.mkdir(parents=True, exist_ok=True)
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()

for i, r in sel.iterrows():
    img = np.array(Image.open(RAIZ / f"dataset/imagens/{r.id}.pgm"))
    Image.fromarray(img).save(png_dir / f"{r.id}.png", compress_level=6)
    jpeglib.from_spatial(img[..., None]).write_spatial(str(jpg_dir / f"{r.id}.jpg"),
                                                       qt=cfg["dct"]["qualidade_jpeg"])
    sel.loc[i, "sha256_png"] = sha(png_dir / f"{r.id}.png")
    sel.loc[i, "sha256_jpeg"] = sha(jpg_dir / f"{r.id}.jpg")
sel.insert(1, "fonte", "BOSSBase 1.01")
sel.insert(2, "resolucao", "512x512"); sel.insert(3, "profundidade_bits", 8)
sel.to_csv(cfg["caminhos"]["manifesto"], index=False, lineterminator="\n")
print(len(sel), "capas prontas")
