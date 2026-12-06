"""Coleta: para cada imagem × técnica × taxa, esconde, mede, grava, detecta e confere.

Grava em results/<modo>/:
    ordem_execucao.csv   combinações na ordem sorteada
    resultados.csv       uma linha por combinação
    tempos.csv           uma linha por bloco cronometrado
    estego/              imagens estego (fora do Git)
Grava o commit do código em cada linha (com "+alteracoes" se houver mudanças sem commit) e
retoma de onde parou se for interrompida.
"""
import datetime
import subprocess

import jpeglib
import numpy as np
import pandas as pd
from PIL import Image

from config import RAIZ
from custo import medir_memoria_processo, medir_memoria_python, medir_tempo
from dct import ac_nao_nulos, capacidade_dct, esconder_dct, extrair_dct, sequencia_dct
from lsb import capacidade_lsb, esconder_lsb, extrair_lsb
from payload import gerar_fluxo, n_bytes, recortar, sha256
from qualidade import qualidade
from quiquadrado import p_max, p_valor_janela_integral
from sementes import fluxos
from spa import spa_carga

TECNICAS = ("lsb", "dct")


def commit_atual() -> str:
    """Commit do código, com "+alteracoes" se houver mudanças sem commit em src/, config.toml ou
    run.py. Só registra: a coleta roda de qualquer forma."""
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=RAIZ,
                            capture_output=True, text=True).stdout.strip()
    sujo = subprocess.run(["git", "status", "--porcelain", "src", "config.toml", "run.py"],
                          cwd=RAIZ, capture_output=True, text=True).stdout.strip()
    return f"{commit}+alteracoes" if commit and sujo else commit


def imagens_do_modo(cfg, modo) -> pd.DataFrame:
    man = pd.read_csv(cfg["caminhos"]["manifesto"], dtype={"id": str})
    if modo == "piloto":
        k = cfg["piloto"]["imagens_por_categoria"]
        return man[man.uso == "piloto"].groupby("categoria", sort=False).head(k)
    return man[man.uso == "experimento"]


def montar_ordem(cfg, modo) -> pd.DataFrame:
    imagens = imagens_do_modo(cfg, modo)
    categoria = dict(zip(imagens["id"], imagens["categoria"]))
    ids = sorted(imagens["id"], key=int)
    combos = pd.DataFrame([{"tecnica": t, "taxa": x, "id": i, "categoria": categoria[i]}
                           for i in ids for t in TECNICAS for x in cfg["taxas"]])
    perm = fluxos(cfg["semente"])["ordem"].permutation(len(combos))
    return combos.iloc[perm].reset_index(drop=True)


def _uma_combinacao(cfg, c, fluxo, commit, pasta_estego):
    cc, inicio = cfg["custo"], datetime.datetime.now().isoformat()
    chave = f"{c.tecnica}_{c.taxa}_{c.id}"
    if c.tecnica == "lsb":
        caminho = cfg["caminhos"]["capas_png"] / f"{c.id}.png"
        capa = np.array(Image.open(caminho))
        capacidade, nz_ac = capacidade_lsb(capa), None
        esconder, extrair = esconder_lsb, extrair_lsb
    else:
        caminho = cfg["caminhos"]["capas_jpeg"] / f"{c.id}.jpg"
        jpg = jpeglib.read_dct(str(caminho)); capa = jpg.Y.copy()
        capacidade, nz_ac = capacidade_dct(capa), ac_nao_nulos(capa)
        esconder, extrair = esconder_dct, extrair_dct

    n = n_bytes(cfg["taxas"][c.taxa], capacidade)
    pl = recortar(fluxo, n)
    estego = esconder(capa, pl)
    tempo_kw = dict(repeticoes=cc["repeticoes"], aquecimento=cc["aquecimento"],
                    chamadas=cc["chamadas_por_repeticao"])
    t_esc = medir_tempo(esconder, capa, pl, **tempo_kw)
    t_ext = medir_tempo(extrair, estego, n, **tempo_kw)
    m_esc = medir_memoria_python(esconder, capa, pl, vezes=cc["memoria_execucoes"])
    m_ext = medir_memoria_python(extrair, estego, n, vezes=cc["memoria_execucoes"])

    # grava a estego e mede no arquivo gravado, como um receptor faria
    if c.tecnica == "lsb":
        arq = pasta_estego / f"{chave}.png"
        Image.fromarray(estego).save(arq, compress_level=6)
        lida = np.array(Image.open(arq))
        recuperado = extrair_lsb(lida, n)
        q = qualidade(capa, lida)
        p_janelas = p_integral = None     # o LSB é avaliado só pela SPA
        carga_spa = spa_carga(lida)
    else:
        arq = pasta_estego / f"{chave}.jpg"
        jpg.Y = estego; jpg.write_dct(str(arq))
        lida = jpeglib.read_dct(str(arq)).Y
        recuperado = extrair_dct(lida, n)
        q = qualidade(jpeglib.read_spatial(str(caminho)).spatial[..., 0],   # JPEG × JPEG decodificados
                      jpeglib.read_spatial(str(arq)).spatial[..., 0])
        seq = sequencia_dct(lida)
        p_janelas = p_max(seq, cfg["detector"]["passos_janela"])
        p_integral = p_valor_janela_integral(seq)
        carga_spa = None                   # a DCT é avaliada só pelo qui-quadrado

    semente = cfg["semente"]
    p_esc = medir_memoria_processo(c.tecnica, "esconder", caminho, n, semente, cc["memoria_execucoes"])
    p_ext = medir_memoria_processo(c.tecnica, "extrair", arq, n, semente, cc["memoria_execucoes"])
    def acrescimo(ms):   # pico − base; None fora do Linux; negativo de uma página vira 0
        return None if ms[0]["pico"] is None else max(max(m["pico"] - m["rss_base"] for m in ms), 0)

    bits_pl = np.unpackbits(np.frombuffer(pl, np.uint8))
    bits_rec = np.unpackbits(np.frombuffer(recuperado, np.uint8))
    linha = {
        "tecnica": c.tecnica, "taxa": c.taxa, "fracao": cfg["taxas"][c.taxa], "id": c.id,
        "categoria": c.categoria,
        "inicio": inicio, "fim": datetime.datetime.now().isoformat(), "commit": commit,
        "capacidade_bits": capacidade, "n_bytes": n, "ocupacao": n * 8 / capacidade,
        "bpp": n * 8 / 262_144, "bpnzac": (n * 8 / nz_ac) if nz_ac else None,
        "sha256_capa": sha256(caminho.read_bytes()), "sha256_payload": sha256(pl),
        "sha256_estego": sha256(arq.read_bytes()),
        "bytes_capa": caminho.stat().st_size, "bytes_estego": arq.stat().st_size,
        **q,
        "p_max": p_janelas,
        "p_valor_janela_integral": p_integral,
        "spa_carga": carga_spa,
        "recuperado_exato": recuperado == pl,
        "ber": float((bits_rec != bits_pl).mean()) if n else 0.0,
        "mem_py_esconder": max(m_esc), "mem_py_extrair": max(m_ext),
        "mem_py_estavel": len(set(m_esc)) == 1 and len(set(m_ext)) == 1,
        "mem_proc_esconder": acrescimo(p_esc), "mem_proc_extrair": acrescimo(p_ext),
        "mem_proc_base_esconder": p_esc[0]["rss_base"], "mem_proc_base_extrair": p_ext[0]["rss_base"],
    }
    tempos = [{"tecnica": c.tecnica, "taxa": c.taxa, "id": c.id, "operacao": op, "repeticao": r,
               "aquecimento": aq, "tempo_s": t, "cpu_s": cpu}
              for op, lista in (("esconder", t_esc), ("extrair", t_ext)) for r, aq, t, cpu in lista]
    return linha, tempos


def conferir_capas(cfg, modo):
    """Garante que as capas no disco são as do manifesto (SHA-256)."""
    erros = []
    for r in imagens_do_modo(cfg, modo).itertuples():
        for pasta, ext, esperado in (("capas_png", "png", r.sha256_png), ("capas_jpeg", "jpg", r.sha256_jpeg)):
            arq = cfg["caminhos"][pasta] / f"{r.id}.{ext}"
            if not arq.exists():
                erros.append(f"falta {arq.name}")
            elif sha256(arq.read_bytes()) != esperado:
                erros.append(f"SHA-256 diferente do manifesto: {arq.name}")
    if erros:
        raise SystemExit("Capas não conferem com o manifesto:\n  " + "\n  ".join(erros[:10]))


def _score_texto(linha):
    if linha["tecnica"] == "lsb":
        return f"spa={linha['spa_carga']:.4f}"
    return f"p_max={linha['p_max']:.3f}"


def coletar(cfg, modo):
    commit = commit_atual()
    conferir_capas(cfg, modo)
    saida = cfg["caminhos"]["resultados"] / modo
    pasta_estego = saida / "estego"; pasta_estego.mkdir(parents=True, exist_ok=True)

    ordem = montar_ordem(cfg, modo)
    ordem.to_csv(saida / "ordem_execucao.csv", index=False, lineterminator="\n")
    fluxo = gerar_fluxo(cfg["semente"])

    arq_res, arq_tempo = saida / "resultados.csv", saida / "tempos.csv"
    feitas = set()
    if arq_res.exists():
        r = pd.read_csv(arq_res, dtype={"id": str})
        feitas = set(zip(r.tecnica, r.taxa, r.id))

    total = len(ordem)
    for k, c in enumerate(ordem.itertuples(), 1):
        if (c.tecnica, c.taxa, c.id) in feitas:
            continue
        linha, tempos = _uma_combinacao(cfg, c, fluxo, commit, pasta_estego)
        pd.DataFrame([linha]).to_csv(arq_res, mode="a", header=not arq_res.exists(),
                                     index=False, lineterminator="\n")
        pd.DataFrame(tempos).to_csv(arq_tempo, mode="a", header=not arq_tempo.exists(),
                                    index=False, lineterminator="\n")
        print(f"[{k}/{total}] {c.tecnica} {c.taxa:5s} {c.id:>5s}  n={linha['n_bytes']:>6d} B  "
              f"{_score_texto(linha)}  rec={linha['recuperado_exato']}", flush=True)
