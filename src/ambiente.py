"""Registro da máquina em que os tempos foram medidos (Seção 3.2.3).

Grava results/<modo>/ambiente.json: CPU, memória, SO, Python, versões das bibliotecas,
governor e turbo (quando o SO expõe), virtualização e commit.
"""
import datetime
import json
import os
import pathlib
import platform
import subprocess
from importlib.metadata import version

import psutil

from config import RAIZ

PACOTES = ("numpy", "pandas", "scipy", "scikit-image", "jpeglib", "pillow", "psutil", "matplotlib")


def _cmd(args):
    try:
        return subprocess.run(args, cwd=RAIZ, capture_output=True, text=True).stdout.strip() or None
    except Exception:
        return None


def _ler(caminho):
    try:
        return pathlib.Path(caminho).read_text().strip()
    except Exception:
        return None


def _modelo_cpu():
    info = _ler("/proc/cpuinfo")
    if info:
        for linha in info.splitlines():
            if "model name" in linha:
                return linha.split(":", 1)[1].strip()
    return platform.processor() or None


def registrar_ambiente(cfg, modo):
    freq = psutil.cpu_freq()
    virt = _cmd(["systemd-detect-virt"])
    if pathlib.Path("/.dockerenv").exists():
        virt = f"{virt or 'desconhecido'} (contêiner Docker)"
    amb = {
        "gerado_em": datetime.datetime.now().astimezone().isoformat(),
        "sistema": platform.platform(),
        "python": platform.python_version(),
        "cpu": {"modelo": _modelo_cpu(), "nucleos_fisicos": psutil.cpu_count(logical=False),
                "nucleos_logicos": psutil.cpu_count(logical=True),
                "freq_mhz": freq._asdict() if freq else None},
        "ram_total_gb": round(psutil.virtual_memory().total / 1024 ** 3, 2),
        "energia": {"governor": _ler("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor"),
                    "intel_no_turbo": _ler("/sys/devices/system/cpu/intel_pstate/no_turbo")},
        "virtualizacao": virt,
        "bibliotecas": {p: version(p) for p in PACOTES},
        "commit": _cmd(["git", "rev-parse", "HEAD"]),
        "alteracoes_sem_commit": [l.strip() for l in (_cmd(["git", "status", "--porcelain", "src",
                                                            "config.toml", "run.py"]) or "").splitlines()],
        "pid": os.getpid(),
    }
    saida = cfg["caminhos"]["resultados"] / modo; saida.mkdir(parents=True, exist_ok=True)
    (saida / "ambiente.json").write_text(json.dumps(amb, indent=2, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
