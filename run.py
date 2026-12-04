"""Ponto de entrada único.

    python run.py piloto        ambiente + capas limpas + coleta + análise, nas imagens do piloto
    python run.py experimento   o mesmo, nas 90 imagens do experimento
    python run.py analise MODO  refaz só as tabelas e figuras a partir dos CSV de results/MODO
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "src"))

from ambiente import registrar_ambiente   # noqa: E402
from analise import analisar              # noqa: E402
from coleta import coletar                # noqa: E402
from config import carregar               # noqa: E402
from limpas import analisar_limpas        # noqa: E402

MODOS = ("piloto", "experimento")


def main(argv):
    cfg = carregar()
    if len(argv) == 2 and argv[1] in MODOS:
        modo = argv[1]
        registrar_ambiente(cfg, modo)
        analisar_limpas(cfg, modo)
        coletar(cfg, modo)
        analisar(cfg, modo)
    elif len(argv) == 3 and argv[1] == "analise" and argv[2] in MODOS:
        analisar(cfg, argv[2])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
