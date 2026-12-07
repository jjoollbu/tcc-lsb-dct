"""Tempo, CPU e memória (Seção 3.7.1).

- Tempo: perf_counter em blocos de chamadas, com blocos de aquecimento descartados na análise.
- CPU: process_time no mesmo bloco (tempo de CPU do processo, não percentual).
- Memória do interpretador: pico do tracemalloc, em passadas separadas do cronômetro,
  porque o tracemalloc deixa o código mais lento.
- Memória do processo: acréscimo de memória física do processo inteiro durante a operação,
  medido num subprocesso novo (memoria_processo.py). Enxerga também o que numpy, libjpeg e
  Pillow alocam fora do Python. Só no Linux (inclusive WSL2 e Docker).
Entra na medição só a função esconder_* ou extrair_*; ler e gravar arquivos fica de fora.
"""
import json
import pathlib
import subprocess
import sys
import time
import tracemalloc

_WORKER = pathlib.Path(__file__).with_name("memoria_processo.py")


def medir_tempo(funcao, *args, repeticoes=35, aquecimento=5, chamadas=100):
    """Lista de (repetição, aquecimento?, tempo_s_por_chamada, cpu_s_por_chamada)."""
    linhas = []
    for r in range(repeticoes):
        t0, c0 = time.perf_counter(), time.process_time()
        for _ in range(chamadas):
            funcao(*args)
        t1, c1 = time.perf_counter(), time.process_time()
        linhas.append((r, r < aquecimento, (t1 - t0) / chamadas, (c1 - c0) / chamadas))
    return linhas


def medir_memoria_python(funcao, *args, vezes=3):
    """Pico de alocação do tracemalloc (bytes) em execuções separadas."""
    picos = []
    for _ in range(vezes):
        tracemalloc.start()
        tracemalloc.reset_peak()
        funcao(*args)
        _, pico = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        picos.append(pico)
    return picos


def medir_memoria_processo(tecnica, operacao, arquivo, n_bytes, semente, vezes=3):
    """Executa a operação em subprocessos novos e devolve a lista de medições (dicts):
    rss_base (psutil, logo antes da operação) e pico (VmHWM durante a operação), em bytes."""
    medidas = []
    for _ in range(vezes):
        r = subprocess.run([sys.executable, str(_WORKER), tecnica, operacao, str(arquivo),
                            str(n_bytes), str(semente)], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"medição de memória falhou: {r.stderr.strip()}")
        medidas.append(json.loads(r.stdout))
    return medidas
