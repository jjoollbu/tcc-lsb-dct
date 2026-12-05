"""Tabelas e figuras do TCC, geradas só a partir dos CSV da coleta (Seção 3.6).

Estatística só descritiva: mediana e intervalo interquartil para custo e qualidade, contagem
de pares por imagem (DCT acima, abaixo ou igual ao LSB), razão DCT/LSB por imagem e
coeficiente de variação do tempo. A detectabilidade é comparada pela AUC (estego contra capas
limpas do mesmo formato) e pela taxa de detecção no limiar do config, sempre ao lado da taxa
de falsos positivos, com IC de Wilson. Nenhum p-valor de comparação entre técnicas.
O detector do LSB vem de [deteccao].lsb no config: "quiquadrado" (p_max, como na DCT) ou "spa"
(spa_carga > limiar_spa). Com "quiquadrado", a SPA aparece só na tabela diagnostico_spa.
Grava em results/<modo>/tabelas/ (CSV e .md prontos para o texto), em
results/<modo>/tabelas/por_textura/ (as mesmas tabelas por categoria de textura) e em
results/<modo>/figuras/.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt   # noqa: E402
import numpy as np                # noqa: E402
import pandas as pd               # noqa: E402
from scipy import stats           # noqa: E402

ROTULO = {"lsb": "LSB (PNG)", "dct": "DCT (JPEG)"}
TECNICAS = ("lsb", "dct")
CATEGORIAS = ("baixa", "media", "alta")

# métrica: (rótulo, divisor para exibir, casas decimais). Tempo e CPU já chegam em ms.
METRICAS_CUSTO = {
    "tempo_esconder": ("Tempo esconder (ms)", 1, 3),
    "tempo_extrair": ("Tempo extrair (ms)", 1, 3),
    "cpu_esconder": ("CPU esconder (ms)", 1, 3),
    "cpu_extrair": ("CPU extrair (ms)", 1, 3),
    "mem_py_esconder": ("Memória Python esconder (KiB)", 1024, 0),
    "mem_py_extrair": ("Memória Python extrair (KiB)", 1024, 0),
    "mem_proc_esconder": ("Memória processo esconder (KiB)", 1024, 0),
    "mem_proc_extrair": ("Memória processo extrair (KiB)", 1024, 0),
}
METRICAS_QUALIDADE = ("psnr", "ssim", "mse")
NOMES_DETECTOR = {"quiquadrado": "qui-quadrado (p_max)", "spa": "SPA (spa_carga)"}


def _detector_spa(cfg):
    return {"nome": "spa", "score": "spa_carga", "limiar": cfg["deteccao"]["limiar_spa"],
            "acusa": lambda s: s > cfg["deteccao"]["limiar_spa"]}


def detector(cfg, tecnica) -> dict:
    """Score e regra de decisão de cada técnica. A DCT usa sempre o qui-quadrado; o LSB usa o
    detector de [deteccao].lsb. Os falsos positivos usam o mesmo detector nas capas limpas."""
    escolha = cfg["deteccao"]["lsb"] if tecnica == "lsb" else "quiquadrado"
    if escolha not in NOMES_DETECTOR:
        raise SystemExit(f'[deteccao].lsb deve ser "quiquadrado" ou "spa", não "{escolha}".')
    if escolha == "spa":
        return _detector_spa(cfg)
    limiar = cfg["detector"]["limiar"]
    return {"nome": "quiquadrado", "score": "p_max", "limiar": limiar, "acusa": lambda s: s >= limiar}


# --- formatação -------------------------------------------------------------

def _num(x, casas=2):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _mediana_iqr(s, casas=2):
    s = s.dropna()
    if s.empty:
        return "–"
    q1, med, q3 = s.quantile([0.25, 0.5, 0.75])
    return f"{_num(med, casas)} [{_num(q1, casas)}; {_num(q3, casas)}]"


def _mediana_faixa(s, casas=0):
    return f"{_num(s.median(), casas)} [{_num(s.min(), casas)}; {_num(s.max(), casas)}]"


def _pct(k, n):
    return f"{_num(100 * k / n, 1)}%" if n else "–"


def _ic_wilson(k, n):
    """IC 95% de Wilson em proporção; nan se n = 0."""
    if n == 0:
        return float("nan"), float("nan")
    ic = stats.binomtest(k, n).proportion_ci(method="wilson")
    return ic.low, ic.high


def _ic_texto(k, n):
    lo, hi = _ic_wilson(k, n)
    return f"[{_num(100 * lo, 1)}; {_num(100 * hi, 1)}]%" if n else "–"


def _taxas(cfg):
    return list(cfg["taxas"])


def _rotulo_taxa(cfg, taxa):
    return f"{cfg['taxas'][taxa]:.0%}"


def _markdown(df):
    def cel(v):
        return _num(v, 3) if isinstance(v, float) else str(v)
    linhas = ["| " + " | ".join(map(str, df.columns)) + " |",
              "|" + "---|" * len(df.columns)]
    linhas += ["| " + " | ".join(cel(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(linhas) + "\n"


def _salvar(df, pasta, nome):
    df.to_csv(pasta / f"{nome}.csv", index=False, lineterminator="\n")
    (pasta / f"{nome}.md").write_text(_markdown(df), encoding="utf-8")


def _por_grupo(res, cfg, funcao):
    linhas = []
    for taxa in _taxas(cfg):
        for tec in TECNICAS:
            g = res[(res.taxa == taxa) & (res.tecnica == tec)]
            if len(g):
                linhas.append({"Técnica": ROTULO[tec], "Taxa": _rotulo_taxa(cfg, taxa),
                               "n": len(g), **funcao(g)})
    return pd.DataFrame(linhas)


# --- medidas ----------------------------------------------------------------

def auc(positivos, negativos) -> float:
    """Proporção dos pares (positivo, negativo) em que o positivo tem score maior; empate vale 0,5.
    Recebe scores sem NaN. Devolve nan se um dos grupos estiver vazio."""
    p = np.asarray(positivos, float)[:, None]
    n = np.asarray(negativos, float)[None, :]
    if p.size == 0 or n.size == 0:
        return float("nan")
    return float((p > n).mean() + 0.5 * (p == n).mean())


def razao(dct: pd.Series, lsb: pd.Series) -> pd.Series:
    """rᵢ = DCT/LSB por imagem (séries indexadas por id). Denominador 0, negativo ou ausente
    dá nan; não há constante somada ao denominador."""
    dct, lsb = dct.align(lsb)
    r = dct / lsb.where(lsb > 0)
    return r.where(np.isfinite(r))


def resumo_razao(r: pd.Series) -> dict:
    v = r.dropna()
    if v.empty:
        return {"mediana": float("nan"), "q1": float("nan"), "q3": float("nan"), "n": 0}
    q1, med, q3 = v.quantile([0.25, 0.5, 0.75])
    return {"mediana": float(med), "q1": float(q1), "q3": float(q3), "n": int(v.size)}


def _tempos_por_imagem(tempos):
    """Média dos blocos fora do aquecimento, por imagem e operação (tempo em ms)."""
    t = tempos[~tempos.aquecimento].groupby(["tecnica", "taxa", "id", "operacao"])[["tempo_s", "cpu_s"]].mean()
    t = t.unstack("operacao")
    t.columns = [f"{'tempo' if m == 'tempo_s' else 'cpu'}_{op}" for m, op in t.columns]
    return (t * 1000).reset_index()


# --- tabelas ----------------------------------------------------------------

def tabela_carga(res, cfg):
    return _por_grupo(res, cfg, lambda g: {
        "Capacidade (bits)": _mediana_faixa(g.capacidade_bits),
        "Payload (bytes)": _mediana_faixa(g.n_bytes),
        "bpp": _mediana_faixa(g.bpp, 4),
        "bpnzAC": _mediana_faixa(g.bpnzac, 3) if g.bpnzac.notna().any() else "–",
    })


def tabela_custo(res, cfg):
    """Uma linha por métrica e taxa: mediana [IIQ] de cada técnica e da razão DCT/LSB por imagem."""
    linhas = []
    for metrica, (rotulo, div, casas) in METRICAS_CUSTO.items():
        for taxa in _taxas(cfg):
            g = res[res.taxa == taxa]
            lsb = g[g.tecnica == "lsb"].set_index("id")[metrica]
            dct = g[g.tecnica == "dct"].set_index("id")[metrica]
            rz = resumo_razao(razao(dct, lsb))
            linhas.append({
                "Métrica": rotulo, "Taxa": _rotulo_taxa(cfg, taxa),
                "LSB": _mediana_iqr(lsb / div, casas), "DCT": _mediana_iqr(dct / div, casas),
                "Razão DCT/LSB (mediana)": rz["mediana"],
                "Razão Q1": rz["q1"], "Razão Q3": rz["q3"], "n razão válida": rz["n"],
            })
    return pd.DataFrame(linhas)


def tabela_qualidade(res, cfg):
    return _por_grupo(res, cfg, lambda g: {
        "PSNR (dB)": _mediana_iqr(g.psnr, 2),
        "SSIM": _mediana_iqr(g.ssim, 5),
        "MSE": _mediana_iqr(g.mse, 4),
    })


def tabela_recuperacao(res, cfg):
    return _por_grupo(res, cfg, lambda g: {
        "Recuperados idênticos": f"{int(g.recuperado_exato.sum())}/{len(g)}",
        "BER máxima": _num(g.ber.max(), 4),
    })


def _deteccao(g, neg, det):
    """Detecção nas estego g e falsos positivos nas capas limpas neg, com o mesmo detector."""
    k, n = int(det["acusa"](g[det["score"]]).sum()), len(g)
    kf, nf = int(det["acusa"](neg[det["score"]]).sum()), len(neg)
    return {"Detector": NOMES_DETECTOR[det["nome"]], "Limiar": det["limiar"],
            "Detectadas": f"{k}/{n}", "Taxa de detecção": _pct(k, n),
            "IC 95% (Wilson)": _ic_texto(k, n),
            "Falsos positivos": f"{kf}/{nf}", "Taxa de falsos positivos": _pct(kf, nf),
            "IC 95% FP (Wilson)": _ic_texto(kf, nf),
            "Score mediano": _num(g[det["score"]].median(), 3)}


def tabela_deteccao(res, limpas, cfg):
    """Detecção no limiar ao lado dos falsos positivos das capas limpas do mesmo formato."""
    def det(g):
        tec = g.tecnica.iloc[0]
        return _deteccao(g, limpas[limpas.tecnica == tec], detector(cfg, tec))
    return _por_grupo(res, cfg, det)


def tabela_auc(res, limpas, cfg):
    """AUC por técnica e taxa. Positivos: estego da técnica e taxa. Negativos: capas limpas do
    formato da técnica (PNG para LSB, JPEG para DCT), as mesmas em todas as taxas."""
    linhas = []
    for taxa in _taxas(cfg):
        for tec in TECNICAS:
            pos = res[(res.taxa == taxa) & (res.tecnica == tec)]
            neg = limpas[limpas.tecnica == tec]
            if not len(pos):
                continue
            det = detector(cfg, tec)
            linha = {"Técnica": ROTULO[tec], "Taxa": _rotulo_taxa(cfg, taxa),
                     "Detector": NOMES_DETECTOR[det["nome"]],
                     "n estego": len(pos), "n limpas": len(neg)}
            for score, nome, nan in ((det["score"], "AUC", "NaN excluídos"),
                                     ("p_valor_janela_integral", "AUC p janela integral",
                                      "NaN excluídos (p janela integral)")):
                sp, sn = pos[score].dropna(), neg[score].dropna()
                linha[nome] = auc(sp, sn)
                linha[nan] = int(len(pos) - len(sp) + len(neg) - len(sn))
            linhas.append(linha)
    return pd.DataFrame(linhas)


def tabela_diagnostico_spa(res, limpas, cfg):
    """SPA no LSB, por taxa, quando o detector do LSB é o qui-quadrado: AUC contra as capas PNG
    limpas e detecção em spa_carga > limiar_spa, com os falsos positivos das mesmas capas."""
    det = _detector_spa(cfg)
    neg = limpas[limpas.tecnica == "lsb"]
    linhas = []
    for taxa in _taxas(cfg):
        pos = res[(res.taxa == taxa) & (res.tecnica == "lsb")]
        if not len(pos):
            continue
        sp, sn = pos.spa_carga.dropna(), neg.spa_carga.dropna()
        linhas.append({"Taxa": _rotulo_taxa(cfg, taxa), "n estego": len(pos), "n limpas": len(neg),
                       "AUC SPA": auc(sp, sn),
                       "NaN excluídos": int(len(pos) - len(sp) + len(neg) - len(sn)),
                       **_deteccao(pos, neg, det)})
    return pd.DataFrame(linhas)


def tabela_pares(res, cfg):
    """Formato longo: por métrica e taxa, quantas imagens têm DCT acima, abaixo ou igual ao LSB."""
    linhas = []
    for metrica in (*METRICAS_CUSTO, *METRICAS_QUALIDADE):
        for taxa in _taxas(cfg):
            p = res[res.taxa == taxa].pivot(index="id", columns="tecnica", values=metrica)
            p = p.reindex(columns=list(TECNICAS)).dropna()
            linhas.append({"Métrica": metrica, "Taxa": _rotulo_taxa(cfg, taxa), "n pares": len(p),
                           "DCT > LSB": int((p.dct > p.lsb).sum()),
                           "DCT < LSB": int((p.dct < p.lsb).sum()),
                           "Empates": int((p.dct == p.lsb).sum())})
    return pd.DataFrame(linhas)


def tabela_cv_tempo(tempos, cfg):
    """CV = desvio-padrão amostral / média dos blocos fora do aquecimento, por imagem × técnica
    × taxa × operação. Resumo: CV mediano e máximo entre as imagens."""
    t = tempos[~tempos.aquecimento.astype(bool)]
    cv = t.groupby(["tecnica", "taxa", "operacao", "id"]).tempo_s.agg(lambda s: s.std(ddof=1) / s.mean())
    linhas = []
    for taxa in _taxas(cfg):
        for tec in TECNICAS:
            for op in ("esconder", "extrair"):
                try:
                    c = cv.loc[(tec, taxa, op)]
                except KeyError:
                    continue
                linhas.append({"Técnica": ROTULO[tec], "Taxa": _rotulo_taxa(cfg, taxa),
                               "Operação": op, "n imagens": int(c.notna().sum()),
                               "CV mediano": float(c.median()), "CV máximo": float(c.max())})
    return pd.DataFrame(linhas)


def gerar_tabelas(res, tempos, limpas, cfg) -> dict:
    """Todas as tabelas, a partir de resultados (com tempo e CPU em ms por imagem), tempos e limpas."""
    return {
        "carga": tabela_carga(res, cfg),
        "custo": tabela_custo(res, cfg),
        "qualidade": tabela_qualidade(res, cfg),
        "recuperacao": tabela_recuperacao(res, cfg),
        "deteccao": tabela_deteccao(res, limpas, cfg),
        "auc": tabela_auc(res, limpas, cfg),
        "pares": tabela_pares(res, cfg),
        "cv_tempo": tabela_cv_tempo(tempos, cfg),
        **({"diagnostico_spa": tabela_diagnostico_spa(res, limpas, cfg)}
           if cfg["deteccao"]["lsb"] == "quiquadrado" else {}),
    }


def tabelas_por_textura(res, tempos, limpas, cfg) -> dict:
    """As mesmas tabelas por categoria de textura, empilhadas com a coluna Textura."""
    categoria = dict(zip(res.id, res.categoria))
    partes = {}
    for cat in CATEGORIAS:
        ids = {i for i, c in categoria.items() if c == cat}
        if not ids:
            continue
        tabs = gerar_tabelas(res[res.id.isin(ids)], tempos[tempos.id.isin(ids)],
                             limpas[limpas.categoria == cat], cfg)
        for nome, df in tabs.items():
            partes.setdefault(nome, []).append(df.assign(Textura=cat)[["Textura", *df.columns]])
    return {nome: pd.concat(dfs, ignore_index=True) for nome, dfs in partes.items()}


# --- figuras ----------------------------------------------------------------

def curva_deteccao(res, limpas, cfg) -> pd.DataFrame:
    """Pontos da figura de curva: AUC e taxa de detecção com IC de Wilson, por técnica e taxa,
    com o detector de cada técnica."""
    linhas = []
    for tec in TECNICAS:
        det = detector(cfg, tec)
        neg = limpas[limpas.tecnica == tec][det["score"]].dropna()
        for taxa in _taxas(cfg):
            g = res[(res.tecnica == tec) & (res.taxa == taxa)]
            if not len(g):
                continue
            k, n = int(det["acusa"](g[det["score"]]).sum()), len(g)
            lo, hi = _ic_wilson(k, n)
            linhas.append({"tecnica": tec, "detector": det["nome"], "fracao": cfg["taxas"][taxa],
                           "auc": auc(g[det["score"]].dropna(), neg),
                           "deteccao": 100 * k / n, "ic_inf": 100 * lo, "ic_sup": 100 * hi})
    return pd.DataFrame(linhas)


def figura_curva(curva, pasta):
    f, (ax_auc, ax_det) = plt.subplots(1, 2, figsize=(10, 4))
    for k, tec in enumerate(TECNICAS):
        c = curva[curva.tecnica == tec].sort_values("fracao")
        x = 100 * c.fracao * 1.06 ** (k - 0.5)       # deslocamento leve para as linhas não se cobrirem
        rotulo = ROTULO[tec] + (" – SPA" if c.detector.iloc[0] == "spa" else "")
        ax_auc.plot(x, c.auc, marker="o", label=rotulo)
        err = np.array([c.deteccao - c.ic_inf, c.ic_sup - c.deteccao])
        ax_det.errorbar(x, c.deteccao, yerr=err, marker="o", capsize=4, label=rotulo)
    taxas = sorted(100 * curva.fracao.unique())
    for ax in (ax_auc, ax_det):
        ax.set_xscale("log")
        ax.set_xticks(taxas, [f"{t:g}%" for t in taxas]); ax.minorticks_off()
        ax.set_xlabel("Ocupação da capacidade")
        ax.legend()
    ax_auc.axhline(0.5, ls="--", c="gray", lw=1)
    ax_auc.set_ylim(0, 1.02); ax_auc.set_ylabel("AUC (estego × capas limpas)")
    ax_det.set_ylim(0, 105); ax_det.set_ylabel("Imagens detectadas (%)")
    f.tight_layout(); f.savefig(pasta / "deteccao_curva.png", dpi=200); plt.close(f)


def figura_psnr(res, cfg, pasta):
    taxas = _taxas(cfg)
    x = np.arange(len(taxas))
    f, ax = plt.subplots(figsize=(6, 4))
    for k, tec in enumerate(TECNICAS):
        q = [res[(res.tecnica == tec) & (res.taxa == t)].psnr.quantile([0.25, 0.5, 0.75]) for t in taxas]
        med = np.array([v[0.5] for v in q])
        err = np.array([[v[0.5] - v[0.25] for v in q], [v[0.75] - v[0.5] for v in q]])
        ax.errorbar(x + (k - 0.5) * 0.1, med, yerr=err, marker="o", capsize=4, label=ROTULO[tec])
    ax.axhline(40, ls="--", c="gray", lw=1)
    ax.set_xticks(x, [_rotulo_taxa(cfg, t) for t in taxas])
    ax.set_xlabel("Ocupação da capacidade"); ax.set_ylabel("PSNR (dB)")
    ax.legend(); f.tight_layout(); f.savefig(pasta / "psnr.png", dpi=200); plt.close(f)


# --- ponto de entrada -------------------------------------------------------

def analisar(cfg, modo):
    base = cfg["caminhos"]["resultados"] / modo
    if not (base / "limpas.csv").exists():
        raise SystemExit(f"Falta {base / 'limpas.csv'}: a AUC e os falsos positivos dependem das capas limpas.")
    res = pd.read_csv(base / "resultados.csv", dtype={"id": str})
    tempos = pd.read_csv(base / "tempos.csv", dtype={"id": str})
    limpas = pd.read_csv(base / "limpas.csv", dtype={"id": str})
    res = res.merge(_tempos_por_imagem(tempos), on=["tecnica", "taxa", "id"])

    tab, fig = base / "tabelas", base / "figuras"
    textura = tab / "por_textura"
    for pasta in (tab, textura, fig):
        pasta.mkdir(exist_ok=True)
        for antigo in [*pasta.glob("*.csv"), *pasta.glob("*.md"), *pasta.glob("*.png")]:
            antigo.unlink()                # tudo é refeito a partir dos CSV; nada de tabela velha
    for nome, df in gerar_tabelas(res, tempos, limpas, cfg).items():
        _salvar(df, tab, nome)
    for nome, df in tabelas_por_textura(res, tempos, limpas, cfg).items():
        _salvar(df, textura, nome)

    figura_psnr(res, cfg, fig)
    figura_curva(curva_deteccao(res, limpas, cfg), fig)
    print(f"tabelas em {tab}\nfiguras em {fig}")
