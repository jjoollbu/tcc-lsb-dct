"""Figuras do TCC: custo, distorção e detectabilidade, LSB × DCT por taxa de ocupação.

Geradas por analise.analisar() ao fim de cada coleta, em results/<modo>/figuras/:
custo_tempo.png, custo_memoria.png, distorcao.png e deteccao.png.

Convenções comuns a todas:
- eixo x = ocupação da capacidade (taxas do config) em escala logarítmica;
- cada técnica com cor, marcador e traço próprios (lê em preto e branco);
- linha = mediana entre as imagens; faixa = intervalo interquartil;
- títulos descritivos: a interpretação fica no texto do TCC.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np                # noqa: E402
import pandas as pd               # noqa: E402

ESTILO = {
    "lsb": {"nome": "LSB (PNG)", "cor": "#257de0", "marcador": "o", "traco": "-"},
    "dct": {"nome": "DCT (JPEG)", "cor": "#f47230", "marcador": "s", "traco": "--"},
}
TEXTO, TEXTO_2, GRADE = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 10, "axes.titleweight": "bold", "axes.labelsize": 9,
    "axes.edgecolor": "#bdbdbd", "axes.labelcolor": TEXTO, "xtick.color": TEXTO_2, "ytick.color": TEXTO_2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRADE,
    "grid.linewidth": 0.6, "axes.axisbelow": True, "legend.frameon": False, "savefig.dpi": 200,
    "savefig.bbox": "tight",
})


def _eixo_taxas(ax, fracoes):
    xs = [100 * f for f in fracoes]
    ax.set_xscale("log")
    ax.set_xticks(xs, [f"{x:g}%" for x in xs])
    ax.minorticks_off()
    ax.set_xlim(min(xs) / 1.5, max(xs) * 1.5)
    ax.grid(axis="x", visible=False)


def _linha(ax, x, med, q1=None, q3=None, tec="lsb", rotulo_fim=True, desloc=1.0):
    e = ESTILO[tec]
    x = np.asarray(x) * desloc
    if q1 is not None:
        ax.fill_between(x, q1, q3, color=e["cor"], alpha=0.15, linewidth=0)
    ax.plot(x, med, e["traco"], color=e["cor"], linewidth=2, marker=e["marcador"], markersize=6,
            markeredgecolor="white", markeredgewidth=1.2, label=e["nome"])
    if rotulo_fim:
        ax.annotate(e["nome"].split()[0], (x[-1], med[-1]), xytext=(8, 0), textcoords="offset points",
                    va="center", fontsize=8, color=TEXTO)


def _resumo(res, metrica, tec, escala=1.0):
    g = res[res.tecnica == tec].groupby("fracao")[metrica]
    q = g.quantile([0.25, 0.5, 0.75]).unstack() * escala
    return 100 * q.index.to_numpy(), q[0.5].to_numpy(), q[0.25].to_numpy(), q[0.75].to_numpy()


def _razoes(res, metrica):
    """Mediana, por taxa, da razão DCT/LSB calculada imagem por imagem."""
    p = res.pivot_table(index=["fracao", "id"], columns="tecnica", values=metrica)
    r = (p["dct"] / p["lsb"]).replace([np.inf, -np.inf], np.nan)
    r[p["lsb"] <= 0] = np.nan
    return r.groupby(level="fracao").median()


def _faixa_razoes(ax, razoes, titulo="DCT/LSB"):
    """Escreve a razão mediana acima de cada taxa, no topo do painel."""
    for f, r in razoes.items():
        if np.isfinite(r):
            ax.annotate(f"×{r:.0f}" if r >= 10 else f"×{r:.1f}", (100 * f, 1.0), xycoords=("data", "axes fraction"),
                        xytext=(0, 4), textcoords="offset points", ha="center", va="bottom", fontsize=8,
                        color=TEXTO_2)
    ax.annotate(titulo, (0, 1.0), xycoords="axes fraction", xytext=(0, 16), textcoords="offset points",
                fontsize=7.5, color=TEXTO_2)


def figura_tempo(res, pasta):
    """Tempo por chamada (ms), esconder e extrair. res já tem tempo_esconder e tempo_extrair em ms."""
    f, axs = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
    for ax, (op, titulo) in zip(axs, (("tempo_esconder", "Esconder"), ("tempo_extrair", "Extrair"))):
        for tec in ESTILO:
            x, med, q1, q3 = _resumo(res, op, tec)
            _linha(ax, x, med, q1, q3, tec)
        _eixo_taxas(ax, sorted(res.fracao.unique()))
        ax.set_yscale("log")
        ax.set_title(titulo, loc="left", pad=26)
        _faixa_razoes(ax, _razoes(res, op), "razão DCT/LSB (mediana)")
        ax.set_xlabel("Ocupação da capacidade")
    axs[0].set_ylabel("Tempo por chamada (ms, escala log)")
    axs[1].legend(loc="lower right")
    f.tight_layout()
    f.suptitle("Custo de tempo por taxa de ocupação", x=0.02, ha="left", fontsize=11,
               fontweight="bold", y=1.06)
    f.savefig(pasta / "custo_tempo.png"); plt.close(f)


def figura_memoria(res, pasta):
    """Pico de memória (KiB): Python (tracemalloc) e processo (pico físico), esconder e extrair."""
    paineis = (("mem_py_esconder", "Python (tracemalloc) · esconder"), ("mem_py_extrair", "Python (tracemalloc) · extrair"),
               ("mem_proc_esconder", "Processo (pico físico) · esconder"), ("mem_proc_extrair", "Processo (pico físico) · extrair"))
    f, axs = plt.subplots(2, 2, figsize=(9, 6.6), sharex=True)
    for ax, (m, titulo) in zip(axs.ravel(), paineis):
        if res[m].isna().all():
            ax.set_title(titulo, loc="left", pad=26)
            ax.text(0.5, 0.5, "sem medição\n(memória do processo só é medida no Linux)", transform=ax.transAxes,
                    ha="center", va="center", fontsize=8, color=TEXTO_2)
            _eixo_taxas(ax, sorted(res.fracao.unique()))
            continue
        for tec in ESTILO:
            x, med, q1, q3 = _resumo(res, m, tec, escala=1 / 1024)
            _linha(ax, x, med, q1, q3, tec)
        _eixo_taxas(ax, sorted(res.fracao.unique()))
        ax.set_yscale("log")
        ax.set_title(titulo, loc="left", pad=26)
        _faixa_razoes(ax, _razoes(res, m), "razão DCT/LSB (mediana)")
    for ax in axs[:, 0]:
        ax.set_ylabel("Pico de memória (KiB, escala log)")
    for ax in axs[1]:
        ax.set_xlabel("Ocupação da capacidade")
    axs[0, 1].legend(loc="lower right")
    f.suptitle("Custo de memória por taxa de ocupação", x=0.02, ha="left", fontsize=11,
               fontweight="bold", y=1.02)
    f.tight_layout(); f.savefig(pasta / "custo_memoria.png"); plt.close(f)


def figura_distorcao(res, pasta):
    """PSNR, MSE e SSIM por taxa (mediana e IIQ) e PSNR por bytes inseridos (cada imagem)."""
    f, axs = plt.subplots(1, 4, figsize=(13, 3.6))
    fr = sorted(res.fracao.unique())
    for ax, (m, titulo, rot, log) in zip(axs[:3], (("psnr", "PSNR", "PSNR (dB)", False),
                                                    ("mse", "MSE", "MSE (escala log)", True),
                                                    ("ssim", "SSIM", "SSIM", False))):
        for tec in ESTILO:
            x, med, q1, q3 = _resumo(res, m, tec)
            _linha(ax, x, med, q1, q3, tec, rotulo_fim=False, desloc=1.06 if tec == "dct" else 0.94)
        _eixo_taxas(ax, fr)
        if log:
            ax.set_yscale("log")
        ax.set_title(titulo, loc="left")
        ax.set_ylabel(rot); ax.set_xlabel("Ocupação da capacidade")
    axs[0].legend(loc="upper right")
    axs[0].axhline(40, color=TEXTO_2, linewidth=1, linestyle=":")
    axs[0].annotate("40 dB", (axs[0].get_xlim()[0], 40), xytext=(4, 3), textcoords="offset points", fontsize=7.5,
                    color=TEXTO_2)
    ax = axs[3]
    for tec, e in ESTILO.items():
        g = res[res.tecnica == tec]
        ax.scatter(g.n_bytes, g.psnr, s=14, marker=e["marcador"], facecolor=e["cor"], edgecolor="white",
                   linewidth=0.5, alpha=0.85, label=e["nome"])
    ax.set_xscale("log")
    ax.set_title("PSNR × bytes inseridos", loc="left")
    ax.set_xlabel("Bytes inseridos (escala log)"); ax.set_ylabel("PSNR (dB)")
    ax.legend(loc="lower left")
    f.suptitle("Distorção por taxa de ocupação e por bytes inseridos", x=0.01, ha="left",
               fontsize=11, fontweight="bold", y=1.05)
    f.tight_layout(); f.savefig(pasta / "distorcao.png"); plt.close(f)


def figura_deteccao(curva, pasta, falsos_positivos):
    """curva: tecnica, fracao, auc, deteccao, ic_inf, ic_sup e, se houver, detector.
    falsos_positivos: {tecnica: taxa em %} nas capas limpas do formato da técnica."""
    f, (ax_auc, ax_det) = plt.subplots(1, 2, figsize=(9, 3.8))
    nomes = {}
    for tec in ESTILO:
        c = curva[curva.tecnica == tec].sort_values("fracao")
        det = c.detector.iloc[0] if "detector" in c else "quiquadrado"
        nomes[tec] = f"{ESTILO[tec]['nome']}, {'SPA' if det == 'spa' else 'qui-quadrado'}"
        x = 100 * c.fracao.to_numpy()
        desloc = 1.06 if tec == "dct" else 0.94
        _linha(ax_auc, x, c.auc.to_numpy(), tec=tec, rotulo_fim=False, desloc=desloc)
        e = ESTILO[tec]
        err = np.array([c.deteccao - c.ic_inf, c.ic_sup - c.deteccao])
        ax_det.errorbar(x * desloc, c.deteccao, yerr=err, fmt=e["traco"], color=e["cor"], linewidth=2,
                        marker=e["marcador"], markersize=6, markeredgecolor="white", markeredgewidth=1.2,
                        capsize=3, elinewidth=1, label=nomes[tec])
        fp = falsos_positivos.get(tec)
        if fp is not None:
            ax_det.axhline(fp, color=e["cor"], linewidth=1, linestyle=":")
            ax_det.annotate(f"falsos positivos {e['nome'].split()[0]}: {fp:.0f}%", (1.0, fp),
                            xycoords=("axes fraction", "data"), xytext=(-2, 3), textcoords="offset points",
                            ha="right", fontsize=7.5, color=TEXTO_2)
    for h in ax_auc.get_lines():
        tec = "lsb" if h.get_color() == ESTILO["lsb"]["cor"] else "dct"
        h.set_label(nomes[tec])
    fr = sorted(curva.fracao.unique())
    for ax in (ax_auc, ax_det):
        _eixo_taxas(ax, fr); ax.set_xlabel("Ocupação da capacidade")
    ax_auc.axhline(0.5, color=TEXTO_2, linewidth=1, linestyle=":")
    ax_auc.annotate("0,5 = não separa", (ax_auc.get_xlim()[0], 0.5), xytext=(4, 3), textcoords="offset points",
                    fontsize=7.5, color=TEXTO_2)
    ax_auc.set_ylim(0.4, 1.03); ax_auc.set_ylabel("AUC (estego × capas limpas)")
    ax_auc.set_title("Separação entre estego e capa limpa (AUC)", loc="left")
    ax_det.set_ylim(0, 105); ax_det.set_ylabel("Imagens detectadas (%)")
    h, l = ax_det.get_legend_handles_labels()
    f.legend(h, l, loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.06))
    ax_det.set_title("Detecção no limiar do detector, com IC 95%", loc="left")
    f.suptitle("Detectabilidade por taxa de ocupação", x=0.02, ha="left", fontsize=11, fontweight="bold", y=1.03)
    f.tight_layout(); f.savefig(pasta / "deteccao.png"); plt.close(f)
