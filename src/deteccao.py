"""Detector de cada técnica (Seção 3.7.3).

- LSB (PNG): SPA de Dumitrescu, Wu e Wang (2003); score = carga estimada (spa_carga),
  detectado se spa_carga > [detector].limiar_spa.
- DCT (JPEG): qui-quadrado de Westfeld e Pfitzmann (2000); score = p_max,
  detectado se p_max >= [detector].limiar.
Coleta, capas limpas e análise usam esta mesma definição.
"""


def detector(cfg, tecnica) -> dict:
    d = cfg["detector"]
    if tecnica == "lsb":
        limiar = d["limiar_spa"]
        return {"nome": "spa", "rotulo": "SPA (carga estimada)", "score": "spa_carga",
                "limiar": limiar, "acusa": lambda s: s > limiar}
    if tecnica == "dct":
        limiar = d["limiar"]
        return {"nome": "quiquadrado", "rotulo": "qui-quadrado (p_max)", "score": "p_max",
                "limiar": limiar, "acusa": lambda s: s >= limiar}
    raise ValueError(f"técnica desconhecida: {tecnica}")
