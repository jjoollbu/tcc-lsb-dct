"""Mede o pico de memória física do processo durante uma única operação.

Roda num processo novo, chamado por custo.medir_memoria_processo:
    python memoria_processo.py <lsb|dct> <esconder|extrair> <arquivo> <n_bytes> <semente>
O arquivo é a capa (esconder) ou a estego (extrair). As bibliotecas das duas técnicas são
importadas sempre, para o ponto de partida ser o mesmo nas duas.
Método (Linux, inclusive WSL2 e Docker): depois de carregar os dados, devolve ao SO a memória
livre (malloc_trim), zera o pico do processo (/proc/self/clear_refs = 5), lê a memória física
atual com o psutil (rss_base), executa a operação uma vez e lê o novo pico (VmHWM).
O acréscimo atribuído à operação é pico − rss_base. Em outros sistemas o pico não pode ser zerado,
e a medição devolve null.
Imprime JSON com rss_base e pico, em bytes.
"""
import ctypes
import gc
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import jpeglib                     # noqa: E402
import numpy as np                 # noqa: E402
import psutil                      # noqa: E402
from PIL import Image              # noqa: E402

from dct import esconder_dct, extrair_dct      # noqa: E402
from lsb import esconder_lsb, extrair_lsb      # noqa: E402
from payload import gerar_fluxo, recortar      # noqa: E402

_PROC = psutil.Process()


SUPORTADO = sys.platform.startswith("linux")


def zerar_pico():
    """Devolve ao SO a memória livre e faz o pico do processo voltar à memória física atual."""
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except OSError:
        pass
    with open("/proc/self/clear_refs", "w") as f:
        f.write("5")


def pico_bytes() -> int:
    """Maior memória física ocupada desde o último zerar_pico (VmHWM, em bytes)."""
    with open("/proc/self/status") as f:
        for linha in f:
            if linha.startswith("VmHWM:"):
                return int(linha.split()[1]) * 1024
    raise RuntimeError("VmHWM não encontrado em /proc/self/status")


def main():
    tecnica, operacao, arquivo, n, semente = sys.argv[1:6]
    n = int(n)
    if tecnica == "lsb":
        dados = np.array(Image.open(arquivo))
        funcao = esconder_lsb if operacao == "esconder" else extrair_lsb
    else:
        dados = jpeglib.read_dct(arquivo).Y.copy()
        funcao = esconder_dct if operacao == "esconder" else extrair_dct
    arg = recortar(gerar_fluxo(int(semente)), n) if operacao == "esconder" else n

    if not SUPORTADO:
        print(json.dumps({"rss_base": None, "pico": None}))
        return
    gc.collect()
    zerar_pico()
    rss_base = _PROC.memory_info().rss
    funcao(dados, arg)
    print(json.dumps({"rss_base": rss_base, "pico": pico_bytes()}))


if __name__ == "__main__":
    main()
