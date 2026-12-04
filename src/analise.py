"""Tabelas e figuras do TCC, geradas só a partir dos CSV da coleta (Seção 3.6).

Estatística: descritiva (mediana e intervalo interquartil) para custo e qualidade, taxa de
detecção com IC de Wilson e, só nas métricas listadas em [analise].wilcoxon do config,
Wilcoxon pareado por imagem (bilateral).
Grava em results/<modo>/tabelas/ (CSV com números brutos e .md prontos para o texto) e
results/<modo>/figuras/.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt   # noqa: E402
import numpy as np                # noqa: E402
import pandas as pd               # noqa: E402
from scipy import stats           # noqa: E402

ROTULO = {"lsb": "LSB (PNG)", "dct": "DCT (JPEG)"}


def _num(x, casas=2):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _mediana_iqr(s, casas=2):
    q1, med, q3 = s.quantile([0.25, 0.5, 0.75])
    return f"{_num(med, casas)} [{_num(q1, casas)}; {_num(q3, casas)}]"


def _mediana_faixa(s, casas=0):
    return f"{_num(s.median(), casas)} [{_num(s.min(), casas)}; {_num(s.max(), casas)}]"


def _ordem_taxas(cfg):
    return list(cfg["taxas"])


def _markdown(df):
    linhas = ["| " + " | ".join(map(str, df.columns)) + " |",
              "|" + "---|" * len(df.columns)]
    linhas += ["| " + " | ".join(map(str, r)) + " |" for r in df.itertuples(index=False)]
    return "\n".join(linhas) + "\n"


def _salvar(df, pasta, nome):
    df.to_csv(pasta / f"{nome}.csv", index=False, lineterminator="\n")
    (pasta / f"{nome}.md").write_text(_markdown(df), encoding="utf-8")


def _por_grupo(res, cfg, funcao):
    linhas = []
    for taxa in _ordem_taxas(cfg):
        for tec in ("lsb", "dct"):
            g = res[(res.taxa == taxa) & (res.tecnica == tec)]
            if len(g):
                linhas.append({"Técnica": ROTULO[tec], "Taxa": f"{taxa} ({cfg['taxas'][taxa]:.0%})",
                               "n": len(g), **funcao(g)})
    return pd.DataFrame(linhas)


def _tempos_por_imagem(tempos):
    """Média dos blocos fora do aquecimento, por imagem e operação (tempo em ms)."""
    t = tempos[~tempos.aquecimento].groupby(["tecnica", "taxa", "id", "operacao"])[["tempo_s", "cpu_s"]].mean()
    t = t.unstack("operacao")
    t.columns = [f"{'tempo' if m == 'tempo_s' else 'cpu'}_{op}" for m, op in t.columns]
    return (t * 1000).reset_index()


def analisar(cfg, modo):
    base = cfg["caminhos"]["resultados"] / modo
    res = pd.read_csv(base / "resultados.csv", dtype={"id": str})
    tempos = pd.read_csv(base / "tempos.csv", dtype={"id": str})
    limpas = pd.read_csv(base / "limpas.csv", dtype={"id": str}) if (base / "limpas.csv").exists() else None
    res = res.merge(_tempos_por_imagem(tempos), on=["tecnica", "taxa", "id"])
    limiar = cfg["detector"]["limiar"]
    res["detectado"] = res.p_max >= limiar
    tab, fig = base / "tabelas", base / "figuras"
    tab.mkdir(exist_ok=True); fig.mkdir(exist_ok=True)

    # 1. Carga inserida
    _salvar(_por_grupo(res, cfg, lambda g: {
        "Capacidade (bits)": _mediana_faixa(g.capacidade_bits),
        "Payload (bytes)": _mediana_faixa(g.n_bytes),
        "bpp": _mediana_faixa(g.bpp, 4),
        "bpnzAC": _mediana_faixa(g.bpnzac, 3) if g.bpnzac.notna().any() else "–",
    }), tab, "carga")

    # 2. Custo computacional
    _salvar(_por_grupo(res, cfg, lambda g: {
        "Tempo esconder (ms)": _mediana_iqr(g.tempo_esconder, 3),
        "Tempo extrair (ms)": _mediana_iqr(g.tempo_extrair, 3),
        "CPU esconder (ms)": _mediana_iqr(g.cpu_esconder, 3),
        "CPU extrair (ms)": _mediana_iqr(g.cpu_extrair, 3),
        "Memória Python esconder (KiB)": _mediana_iqr(g.mem_py_esconder / 1024, 0),
        "Memória processo esconder (KiB)": _mediana_iqr(g.mem_proc_esconder / 1024, 0),
        "Memória Python extrair (KiB)": _mediana_iqr(g.mem_py_extrair / 1024, 0),
        "Memória processo extrair (KiB)": _mediana_iqr(g.mem_proc_extrair / 1024, 0),
    }), tab, "custo")

    # 3. Qualidade
    _salvar(_por_grupo(res, cfg, lambda g: {
        "PSNR (dB)": _mediana_iqr(g.psnr, 2),
        "SSIM": _mediana_iqr(g.ssim, 5),
        "MSE": _mediana_iqr(g.mse, 4),
    }), tab, "qualidade")

    # 4. Recuperação
    _salvar(_por_grupo(res, cfg, lambda g: {
        "Recuperados idênticos": f"{int(g.recuperado_exato.sum())}/{len(g)}",
        "BER máxima": _num(g.ber.max(), 4),
    }), tab, "recuperacao")

    # 5. Detecção
    def det(g):
        k, n = int(g.detectado.sum()), len(g)
        ic = stats.binomtest(k, n).proportion_ci(method="wilson")
        return {"Detectadas": f"{k}/{n}", "Taxa de detecção": f"{_num(100 * k / n, 1)}%",
                "IC 95% (Wilson)": f"[{_num(100 * ic.low, 1)}; {_num(100 * ic.high, 1)}]%",
                "p_max mediano": _num(g.p_max.median(), 3)}
    _salvar(_por_grupo(res, cfg, det), tab, "deteccao")

    if limpas is not None:
        linhas = []
        for tec in ("lsb", "dct"):
            g = limpas[limpas.tecnica == tec]
            k, n = int(g.falso_positivo.sum()), len(g)
            ic = stats.binomtest(k, n).proportion_ci(method="wilson")
            linhas.append({"Técnica": ROTULO[tec], "n": n, "Falsos positivos": f"{k}/{n}",
                           "Taxa": f"{_num(100 * k / n, 1)}%",
                           "IC 95% (Wilson)": f"[{_num(100 * ic.low, 1)}; {_num(100 * ic.high, 1)}]%"})
        _salvar(pd.DataFrame(linhas), tab, "falsos_positivos")

    # 6. Wilcoxon pareado, só nas métricas pedidas no config
    linhas = []
    for metrica in cfg["analise"]["wilcoxon"]:
        for taxa in _ordem_taxas(cfg):
            p = res[res.taxa == taxa].pivot(index="id", columns="tecnica", values=metrica).dropna()
            d = p["dct"] - p["lsb"]
            teste = stats.wilcoxon(p["dct"], p["lsb"]) if (d != 0).any() else None
            linhas.append({"Métrica": metrica, "Taxa": taxa, "n pares": len(p),
                           "DCT > LSB": int((d > 0).sum()), "DCT < LSB": int((d < 0).sum()),
                           "p": _num(teste.pvalue, 4) if teste else "–"})
    if linhas:
        _salvar(pd.DataFrame(linhas), tab, "wilcoxon")

    _figuras(res, cfg, fig)
    print(f"tabelas em {tab}\nfiguras em {fig}")


def _figuras(res, cfg, pasta):
    taxas = _ordem_taxas(cfg)
    x = np.arange(len(taxas))
    rotulos = [f"{cfg['taxas'][t]:.0%}" for t in taxas]

    f, ax = plt.subplots(figsize=(6, 4))
    for k, tec in enumerate(("lsb", "dct")):
        q = [res[(res.tecnica == tec) & (res.taxa == t)].psnr.quantile([0.25, 0.5, 0.75]) for t in taxas]
        med = np.array([v[0.5] for v in q])
        err = np.array([[v[0.5] - v[0.25] for v in q], [v[0.75] - v[0.5] for v in q]])
        ax.errorbar(x + (k - 0.5) * 0.1, med, yerr=err, marker="o", capsize=4, label=ROTULO[tec])
    ax.axhline(40, ls="--", c="gray", lw=1)
    ax.set_xticks(x, rotulos); ax.set_xlabel("Ocupação da capacidade"); ax.set_ylabel("PSNR (dB)")
    ax.legend(); f.tight_layout(); f.savefig(pasta / "psnr.png", dpi=200); plt.close(f)

    f, ax = plt.subplots(figsize=(6, 4))
    for k, tec in enumerate(("lsb", "dct")):
        taxa_det, inf, sup = [], [], []
        for t in taxas:
            g = res[(res.tecnica == tec) & (res.taxa == t)]
            kk, n = int(g.detectado.sum()), len(g)
            ic = stats.binomtest(kk, n).proportion_ci(method="wilson")
            taxa_det.append(100 * kk / n); inf.append(100 * ic.low); sup.append(100 * ic.high)
        taxa_det = np.array(taxa_det)
        err = np.array([taxa_det - np.array(inf), np.array(sup) - taxa_det])
        ax.errorbar(x + (k - 0.5) * 0.1, taxa_det, yerr=err, marker="o", capsize=4, label=ROTULO[tec])
    ax.set_ylim(0, 105)
    ax.set_xticks(x, rotulos); ax.set_xlabel("Ocupação da capacidade"); ax.set_ylabel("Imagens detectadas (%)")
    ax.legend(); f.tight_layout(); f.savefig(pasta / "deteccao.png", dpi=200); plt.close(f)
