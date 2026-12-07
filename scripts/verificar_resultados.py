"""Confere os resultados de uma coleta por caminhos independentes da análise.

Uso:
    python scripts/verificar_resultados.py experimento     # ou: piloto

Não importa nada de src/: relê o config e os CSV brutos, recalcula cada número das tabelas
geradas por src/analise.py por outro caminho e confere valores que a teoria prevê. Cada linha do
relatório diz OK ou FALHA; se houver alguma FALHA, o script termina com código 1.
O relatório também é gravado em results/<modo>/verificacao.txt.

Conferências:
- estrutura: número de combinações, capas limpas e blocos de tempo; um commit só, sem alterações;
- carga: bytes = piso(fração × capacidade ÷ 8), capacidade DCT igual à do manifesto, payload igual
  ao prefixo do fluxo PCG64 regerado aqui (SHA-256 de cada linha);
- recuperação: todas as mensagens idênticas, BER zero;
- qualidade: PSNR = 10·log10(255²/MSE); SSIM entre 0 e 1; MSE do LSB perto de metade da ocupação;
- SPA: carga estimada nas estego LSB perto da fração inserida;
- tabelas: cada número de carga, custo, qualidade, recuperacao, deteccao, confusao, auc, pares e
  cv_tempo recalculado a partir dos CSV brutos (AUC pelo Mann-Whitney do SciPy; IC de Wilson pela fórmula).
"""
import hashlib
import math
import re
import sys
import tomllib
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu

RAIZ = Path(__file__).resolve().parents[1]
ROTULO = {"lsb": "LSB (PNG)", "dct": "DCT (JPEG)"}
TECNICAS = ("lsb", "dct")
PIXELS = 512 * 512
SHA_FLUXO = "c52e2e46175a8f12c4f2c2c88f0da79081c68f1ca6fc3e6f5f5362486c221f91"

relatorio = []
falhas = 0


def checar(ok, descricao, detalhe=""):
    global falhas
    falhas += not ok
    linha = f"{'OK   ' if ok else 'FALHA'}  {descricao}" + (f"  ({detalhe})" if detalhe else "")
    relatorio.append(linha)
    print(linha)


def aviso(descricao):
    relatorio.append(f"AVISO  {descricao}")
    print(f"AVISO  {descricao}")


# --- leitura de números formatados nas tabelas ("1.008 [906; 1.189]", "33,3%") ------------------

def numeros(texto):
    """Lista de (valor, casas decimais) de um texto no formato brasileiro das tabelas."""
    saida = []
    for m in re.findall(r"-?\d[\d.]*(?:,\d+)?", str(texto)):
        casas = len(m.split(",")[1]) if "," in m else 0
        saida.append((float(m.replace(".", "").replace(",", ".")), casas))
    return saida


def confere(formatado, esperados, descricao):
    """Cada número do texto formatado deve bater com o esperado, até meia unidade da última casa."""
    lidos = numeros(formatado)
    if len(lidos) != len(esperados):
        checar(False, descricao, f"lido {formatado!r}, esperado {esperados}")
        return
    for (v, casas), e in zip(lidos, esperados):
        tol = 0.5 * 10 ** -casas + 1e-9 * max(1, abs(e))
        if not abs(v - e) <= tol:
            checar(False, descricao, f"lido {formatado!r}, esperado {esperados}")
            return
    checar(True, descricao)


def perto(a, b, tol=1e-9):
    return (pd.isna(a) and pd.isna(b)) or abs(float(a) - float(b)) <= tol


# --- cálculos independentes --------------------------------------------------------------------

def wilson(k, n, z=1.959963984540054):
    p = k / n
    centro = (p + z * z / (2 * n)) / (1 + z * z / n)
    meia = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centro - meia), min(1.0, centro + meia)


def auc_mw(pos, neg):
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    return mannwhitneyu(pos, neg).statistic / (len(pos) * len(neg))


def iqr(s):
    q1, med, q3 = s.quantile([0.25, 0.5, 0.75])
    return [med, q1, q3]


def faixa(s):
    return [s.median(), s.min(), s.max()]


def main(modo):
    cfg = tomllib.loads((RAIZ / "config.toml").read_text(encoding="utf-8"))
    base = RAIZ / cfg["caminhos"]["resultados"] / modo
    tab = base / "tabelas"
    res = pd.read_csv(base / "resultados.csv", dtype={"id": str})
    tempos = pd.read_csv(base / "tempos.csv", dtype={"id": str})
    limpas = pd.read_csv(base / "limpas.csv", dtype={"id": str})
    man = pd.read_csv(RAIZ / cfg["caminhos"]["manifesto"], dtype={"id": str})
    taxas = cfg["taxas"]
    rot_taxa = {t: f"{100 * f:g}%" for t, f in taxas.items()}
    det = cfg["detector"]
    custo = cfg["custo"]

    # --- estrutura ---
    if modo == "piloto":
        k = cfg["piloto"]["imagens_por_categoria"]
        imagens = man[man.uso == "piloto"].groupby("categoria", sort=False).head(k)
    else:
        imagens = man[man.uso == "experimento"]
    n_img = len(imagens)
    esperado = n_img * len(TECNICAS) * len(taxas)
    checar(len(res) == esperado, f"{esperado} combinações ({n_img} imagens × 2 técnicas × {len(taxas)} taxas)",
           f"encontradas {len(res)}")
    checar(not res.duplicated(["tecnica", "taxa", "id"]).any(), "nenhuma combinação repetida")
    checar(set(res.id) == set(imagens.id), "imagens dos resultados = imagens do modo no manifesto")
    checar(len(limpas) == 2 * n_img and set(limpas.id) == set(imagens.id),
           f"{2 * n_img} capas limpas ({n_img} PNG + {n_img} JPEG)", f"encontradas {len(limpas)}")
    blocos = esperado * 2 * custo["repeticoes"]
    checar(len(tempos) == blocos, f"{blocos} blocos de tempo (combinações × 2 operações × {custo['repeticoes']})",
           f"encontrados {len(tempos)}")
    por_op = tempos.groupby(["tecnica", "taxa", "id", "operacao"]).aquecimento.agg(["size", "sum"])
    checar((por_op["size"] == custo["repeticoes"]).all() and (por_op["sum"] == custo["aquecimento"]).all(),
           f"cada operação com {custo['repeticoes']} blocos, {custo['aquecimento']} de aquecimento")
    commits = res.commit.unique()
    checar(len(commits) == 1, "um único commit em todas as linhas", ", ".join(map(str, commits)))
    if any("+alteracoes" in str(c) for c in commits):
        aviso("a coleta rodou com alterações sem commit (+alteracoes)")

    # --- carga e payload ---
    cap_man = dict(zip(man.id, man.capacidade_dct_bits))
    cap_esp = np.where(res.tecnica == "lsb", PIXELS, res.id.map(cap_man))
    checar((res.capacidade_bits.to_numpy() == cap_esp).all(),
           "capacidade: 262.144 bits no LSB e a do manifesto na DCT")
    n_esp = [int(Fraction(str(taxas[t])) * c // 8) for t, c in zip(res.taxa, res.capacidade_bits)]
    checar((res.n_bytes.to_numpy() == np.array(n_esp)).all(), "bytes = piso(fração × capacidade ÷ 8) em todas as linhas")
    checar((res.ocupacao <= 1).all(), "ocupação nunca passa de 100%")
    ss = np.random.SeedSequence(cfg["semente"]).spawn(4)[0]
    fluxo = np.random.default_rng(ss).integers(0, 256, PIXELS // 8, dtype="uint8").tobytes()
    checar(hashlib.sha256(fluxo).hexdigest() == SHA_FLUXO, "fluxo do payload regerado tem o SHA-256 publicado")
    sha_esp = {n: hashlib.sha256(fluxo[:n]).hexdigest() for n in res.n_bytes.unique()}
    checar((res.sha256_payload == res.n_bytes.map(sha_esp)).all(),
           "payload de cada linha = prefixo do fluxo (SHA-256)")

    # --- recuperação ---
    checar(res.recuperado_exato.all(), "todas as mensagens recuperadas idênticas",
           f"{int(res.recuperado_exato.sum())}/{len(res)}")
    checar((res.ber == 0).all(), "BER zero em todas as linhas")

    # --- qualidade ---
    psnr_esp = 10 * np.log10(255 ** 2 / res.mse)
    checar(np.allclose(res.psnr, psnr_esp, rtol=0, atol=1e-6), "PSNR = 10·log10(255²/MSE) em todas as linhas")
    checar(res.ssim.between(0, 1).all(), "SSIM entre 0 e 1")
    lsb = res[res.tecnica == "lsb"]
    razao_mse = lsb.mse / (lsb.ocupacao / 2)
    checar(razao_mse.between(0.85, 1.15).all() and abs(razao_mse.median() - 1) < 0.05,
           "MSE do LSB perto de metade da ocupação (metade dos bits troca o pixel)",
           f"MSE ÷ (ocupação/2): mediana {razao_mse.median():.3f}, faixa [{razao_mse.min():.3f}; {razao_mse.max():.3f}]")

    # --- SPA ---
    if "spa_carga" in lsb and lsb.spa_carga.notna().all():
        for t, f in taxas.items():
            med = lsb[lsb.taxa == t].spa_carga.median()
            checar(abs(med - f) <= 0.03, f"SPA estima a carga inserida no LSB em {rot_taxa[t]}",
                   f"mediana {med:.4f} para fração {f}")

    # --- tabelas ---
    def linha(df, **filtro):
        m = np.ones(len(df), bool)
        for k_, v in filtro.items():
            m &= df[k_].astype(str) == str(v)
        sel = df[m]
        return sel.iloc[0] if len(sel) == 1 else None

    def g(tec, t, df=res):
        return df[(df.tecnica == tec) & (df.taxa == t)]

    carga = pd.read_csv(tab / "carga.csv", dtype=str)
    qual = pd.read_csv(tab / "qualidade.csv", dtype=str)
    rec = pd.read_csv(tab / "recuperacao.csv", dtype=str)
    detc = pd.read_csv(tab / "deteccao.csv", dtype=str)
    conf = pd.read_csv(tab / "confusao.csv", dtype=str)
    auct = pd.read_csv(tab / "auc.csv")
    for t in taxas:
        for tec in TECNICAS:
            x, r = g(tec, t), ROTULO[tec]
            lc = linha(carga, **{"Técnica": r, "Taxa": rot_taxa[t]})
            confere(lc["Capacidade (bits)"], faixa(x.capacidade_bits), f"carga: capacidade {r} {rot_taxa[t]}")
            confere(lc["Payload (bytes)"], faixa(x.n_bytes), f"carga: bytes {r} {rot_taxa[t]}")
            lq = linha(qual, **{"Técnica": r, "Taxa": rot_taxa[t]})
            for col, m in (("PSNR (dB)", "psnr"), ("SSIM", "ssim"), ("MSE", "mse")):
                confere(lq[col], iqr(x[m]), f"qualidade: {m} {r} {rot_taxa[t]}")
            lr = linha(rec, **{"Técnica": r, "Taxa": rot_taxa[t]})
            checar(lr["Recuperados idênticos"] == f"{int(x.recuperado_exato.sum())}/{len(x)}",
                   f"recuperação: {r} {rot_taxa[t]}")

            # detecção e falsos positivos com o detector de cada técnica, relido do config
            neg = limpas[limpas.tecnica == tec]
            if tec == "lsb":
                acusa = lambda s: s > det["limiar_spa"]
                col = "spa_carga"
            else:
                acusa = lambda s: s >= det["limiar"]
                col = "p_max"
            k_, n_ = int(acusa(x[col]).sum()), len(x)
            kf, nf = int(acusa(neg[col]).sum()), len(neg)
            ld = linha(detc, **{"Técnica": r, "Taxa": rot_taxa[t]})
            checar(ld["Detectadas"] == f"{k_}/{n_}", f"detecção: contagem {r} {rot_taxa[t]}",
                   f"tabela {ld['Detectadas']}, recalculado {k_}/{n_}")
            checar(ld["Falsos positivos"] == f"{kf}/{nf}", f"detecção: falsos positivos {r} {rot_taxa[t]}",
                   f"tabela {ld['Falsos positivos']}, recalculado {kf}/{nf}")
            confere(ld["IC 95% (Wilson)"], [100 * v for v in wilson(k_, n_)], f"detecção: IC Wilson {r} {rot_taxa[t]}")
            confere(ld["IC 95% FP (Wilson)"], [100 * v for v in wilson(kf, nf)], f"detecção: IC Wilson FP {r} {rot_taxa[t]}")

            # matriz de confusão: positivos = estego da taxa; negativos = as capas limpas do formato
            lm = linha(conf, **{"Técnica": r, "Taxa": rot_taxa[t]})
            vp, fn, fp, vn = k_, n_ - k_, kf, nf - kf
            lido_m = [int(lm[c]) for c in ("VP", "FN", "FP", "VN")]
            checar(lido_m == [vp, fn, fp, vn], f"confusão: VP, FN, FP, VN {r} {rot_taxa[t]}",
                   f"tabela {lido_m}, recalculado {[vp, fn, fp, vn]}")
            for col_m, valor in (("Sensibilidade", vp / (vp + fn)), ("Especificidade", vn / (vn + fp)),
                                 ("Taxa de falsos positivos", fp / (fp + vn)),
                                 ("Acurácia", (vp + vn) / (vp + fn + fp + vn)),
                                 ("Precisão", vp / (vp + fp))):
                confere(lm[col_m], [100 * valor], f"confusão: {col_m.lower()} {r} {rot_taxa[t]}")

            la = auct[(auct["Técnica"] == r) & (auct["Taxa"] == rot_taxa[t])].iloc[0]
            a = auc_mw(x[col].dropna(), neg[col].dropna())
            checar(perto(la["AUC"], a), f"AUC (Mann-Whitney) {r} {rot_taxa[t]}", f"tabela {la['AUC']:.6f}, recalculado {a:.6f}")
            if tec == "dct":
                a2 = auc_mw(x.p_valor_janela_integral.dropna(), neg.p_valor_janela_integral.dropna())
                checar(perto(la["AUC p janela integral"], a2), f"AUC p janela integral {r} {rot_taxa[t]}")

    # custo: tempo e CPU por imagem = média dos blocos válidos, em ms; memória em KiB
    validos = tempos[~tempos.aquecimento]
    por_img = validos.groupby(["tecnica", "taxa", "id", "operacao"])[["tempo_s", "cpu_s"]].mean() * 1000
    metricas = {}
    for op in ("esconder", "extrair"):
        metricas[f"Tempo {op} (ms)"] = por_img.tempo_s.xs(op, level="operacao")
        metricas[f"CPU {op} (ms)"] = por_img.cpu_s.xs(op, level="operacao")
        for tipo, nome in (("py", "Python"), ("proc", "processo")):
            metricas[f"Memória {nome} {op} (KiB)"] = res.set_index(["tecnica", "taxa", "id"])[f"mem_{tipo}_{op}"] / 1024
    custo_t = pd.read_csv(tab / "custo.csv", dtype=str)
    for rotulo, serie in metricas.items():
        for t in taxas:
            lc = linha(custo_t, **{"Métrica": rotulo, "Taxa": rot_taxa[t]})
            if lc is None:
                checar(False, f"custo: linha {rotulo} {rot_taxa[t]} existe")
                continue
            s_l = serie.xs(("lsb", t), level=("tecnica", "taxa"))
            s_d = serie.xs(("dct", t), level=("tecnica", "taxa"))
            confere(lc["LSB"], iqr(s_l), f"custo: {rotulo} LSB {rot_taxa[t]}")
            confere(lc["DCT"], iqr(s_d), f"custo: {rotulo} DCT {rot_taxa[t]}")
            rz = (s_d / s_l.where(s_l > 0)).replace([np.inf, -np.inf], np.nan).dropna()
            ok = all(perto(float(lc[c]), v, 1e-6 * max(1, abs(v))) for c, v in
                     (("Razão DCT/LSB (mediana)", rz.median()), ("Razão Q1", rz.quantile(0.25)),
                      ("Razão Q3", rz.quantile(0.75)))) and int(lc["n razão válida"]) == len(rz)
            checar(ok, f"custo: razão DCT/LSB {rotulo} {rot_taxa[t]}", f"mediana recalculada {rz.median():.4f}")

    # pares: DCT acima, abaixo ou igual ao LSB, imagem a imagem
    pares = pd.read_csv(tab / "pares.csv", dtype=str)
    nomes_pares = {"tempo_esconder": metricas["Tempo esconder (ms)"], "tempo_extrair": metricas["Tempo extrair (ms)"],
                   "cpu_esconder": metricas["CPU esconder (ms)"], "cpu_extrair": metricas["CPU extrair (ms)"]}
    idx = res.set_index(["tecnica", "taxa", "id"])
    for m in ("mem_py_esconder", "mem_py_extrair", "mem_proc_esconder", "mem_proc_extrair", "psnr", "ssim", "mse"):
        nomes_pares[m] = idx[m]
    for m, serie in nomes_pares.items():
        for t in taxas:
            d = serie.xs(("dct", t), level=("tecnica", "taxa"))
            l_ = serie.xs(("lsb", t), level=("tecnica", "taxa"))
            d, l_ = d.align(l_, join="inner")
            ok_ = d.notna() & l_.notna()
            d, l_ = d[ok_], l_[ok_]
            lp = linha(pares, **{"Métrica": m, "Taxa": rot_taxa[t]})
            esperado_p = [len(d), int((d > l_).sum()), int((d < l_).sum()), int((d == l_).sum())]
            lido = [int(lp[c]) for c in ("n pares", "DCT > LSB", "DCT < LSB", "Empates")]
            checar(lido == esperado_p, f"pares: {m} {rot_taxa[t]}", f"tabela {lido}, recalculado {esperado_p}")

    # CV do tempo: desvio padrão amostral ÷ média dos blocos válidos de cada imagem
    cv_t = pd.read_csv(tab / "cv_tempo.csv")
    cv = validos.groupby(["tecnica", "taxa", "operacao", "id"]).tempo_s.agg(lambda s: s.std(ddof=1) / s.mean())
    for t in taxas:
        for tec in TECNICAS:
            for op in ("esconder", "extrair"):
                c = cv.loc[(tec, t, op)]
                lv = cv_t[(cv_t["Técnica"] == ROTULO[tec]) & (cv_t["Taxa"] == rot_taxa[t]) & (cv_t["Operação"] == op)].iloc[0]
                checar(perto(lv["CV mediano"], c.median(), 1e-9) and perto(lv["CV máximo"], c.max(), 1e-9),
                       f"CV do tempo {ROTULO[tec]} {rot_taxa[t]} {op}")

    total = sum(1 for l in relatorio if not l.startswith("AVISO"))
    resumo = f"\n{total - falhas} de {total} conferências OK; {falhas} falha(s)."
    print(resumo)
    (base / "verificacao.txt").write_text("\n".join(relatorio) + resumo + "\n", encoding="utf-8")
    return 1 if falhas else 0


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("piloto", "experimento"):
        sys.exit("uso: python scripts/verificar_resultados.py piloto|experimento")
    sys.exit(main(sys.argv[1]))
