"""Testes da análise com tabelas sintéticas pequenas (não precisam de imagens nem de coleta)."""
import numpy as np
import pandas as pd
import pytest

import analise
import figuras
from analise import (auc, curva_deteccao, gerar_tabelas, razao, resumo_razao,
                     tabela_auc, tabela_confusao, tabela_cv_tempo, tabela_deteccao, tabela_pares,
                     tabelas_por_textura)

CFG = {"taxas": {"t01": 0.01, "t05": 0.05, "t20": 0.20, "t100": 1.00},
       "detector": {"limiar": 0.95, "passos_janela": 100, "limiar_spa": 0.018}}
METRICAS = [*analise.METRICAS_CUSTO, *analise.METRICAS_QUALIDADE]
FIGURAS = {"custo_tempo.png", "custo_memoria.png", "distorcao.png", "deteccao.png"}


def _sinteticos(n_por_categoria=3, semente=0):
    """resultados (já com tempo e CPU por imagem), tempos e limpas coerentes entre si."""
    rng = np.random.default_rng(semente)
    cats = [c for c in analise.CATEGORIAS for _ in range(n_por_categoria)]
    ids = [(str(1000 + j), c) for j, c in enumerate(cats)]
    res, tempos, limpas = [], [], []
    for i, cat in ids:
        for tec in analise.TECNICAS:
            lsb = tec == "lsb"
            limpas.append({"id": i, "categoria": cat, "tecnica": tec,
                           "p_max": np.nan if lsb else rng.uniform(0, 0.5),
                           "p_valor_janela_integral": np.nan if lsb else rng.uniform(0, 0.5),
                           "spa_carga": rng.uniform(-0.01, 0.03) if lsb else np.nan})
            for taxa, fr in CFG["taxas"].items():
                linha = {"tecnica": tec, "taxa": taxa, "id": i, "categoria": cat, "fracao": fr,
                         "p_max": np.nan if lsb else rng.uniform(0.3, 1),
                         "p_valor_janela_integral": np.nan if lsb else rng.uniform(0, 1),
                         "spa_carga": rng.uniform(0, 2 * fr) if lsb else np.nan,
                         "capacidade_bits": 1000, "n_bytes": 10, "bpp": 0.1, "bpnzac": np.nan,
                         "recuperado_exato": True, "ber": 0.0}
                linha.update({m: rng.uniform(1, 10) for m in METRICAS})
                res.append(linha)
                for op in ("esconder", "extrair"):
                    for r in range(5):
                        tempos.append({"tecnica": tec, "taxa": taxa, "id": i, "operacao": op,
                                       "repeticao": r, "aquecimento": r < 1,
                                       "tempo_s": rng.uniform(1e-3, 2e-3), "cpu_s": 1e-3})
    return pd.DataFrame(res), pd.DataFrame(tempos), pd.DataFrame(limpas)


# --- AUC -------------------------------------------------------------------

def test_auc_casos_limite():
    assert auc([0.9, 0.8], [0.1, 0.2, 0.3]) == 1.0
    assert auc([0.1, 0.2], [0.8, 0.9]) == 0.0
    assert auc([0.1, 0.9], [0.1, 0.9]) == 0.5          # mesmos scores nos dois grupos
    assert auc([0.5, 0.5], [0.5, 0.5, 0.5]) == 0.5     # tudo empata
    assert np.isnan(auc([], [0.1]))


def test_auc_usa_negativos_do_formato_certo_e_os_mesmos_em_todas_as_taxas():
    res, _, limpas = _sinteticos()
    res.loc[res.tecnica == "lsb", "spa_carga"] = 0.5
    res.loc[res.tecnica == "dct", "p_max"] = 0.5
    # PNG limpas abaixo das estego e JPEG limpas acima: só o formato certo dá 1 para LSB e 0 para DCT
    limpas.loc[limpas.tecnica == "lsb", "spa_carga"] = 0.1
    limpas.loc[limpas.tecnica == "dct", "p_max"] = 0.9
    t = tabela_auc(res, limpas, CFG)
    assert (t[t["Técnica"] == analise.ROTULO["lsb"]]["AUC"] == 1.0).all()
    assert (t[t["Técnica"] == analise.ROTULO["dct"]]["AUC"] == 0.0).all()
    n_png = int((limpas.tecnica == "lsb").sum())
    assert (t["n limpas"] == n_png).all() and t["n limpas"].nunique() == 1
    assert len(t) == 2 * len(CFG["taxas"])


def test_auc_exclui_e_conta_nan():
    res, _, limpas = _sinteticos()
    res.loc[(res.tecnica == "lsb") & (res.taxa == "t01"), "spa_carga"] = [np.nan] + [1.0] * 8
    limpas.loc[limpas.index[limpas.tecnica == "lsb"][0], "spa_carga"] = np.nan
    t = tabela_auc(res, limpas, CFG).set_index(["Técnica", "Taxa"])
    lsb = analise.ROTULO["lsb"]
    assert t.loc[(lsb, "1%"), "NaN excluídos"] == 2               # uma estego e uma limpa
    assert t.loc[(lsb, "1%"), "AUC"] == 1.0                       # o NaN não entra como empate
    assert t.loc[(lsb, "5%"), "NaN excluídos"] == 1               # a mesma limpa, em todas as taxas
    assert (t["NaN excluídos"].loc[analise.ROTULO["dct"]] == 0).all()


# --- detecção e figura -----------------------------------------------------

def test_deteccao_traz_falsos_positivos_do_mesmo_formato():
    res, _, limpas = _sinteticos()
    limpas.loc[limpas.tecnica == "dct", "p_max"] = 0.0
    limpas.loc[limpas.tecnica == "lsb", "spa_carga"] = 0.5    # todas as PNG limpas acusadas pela SPA
    t = tabela_deteccao(res, limpas, CFG)
    n = int((limpas.tecnica == "lsb").sum())
    lsb, dct = t[t["Técnica"] == analise.ROTULO["lsb"]], t[t["Técnica"] == analise.ROTULO["dct"]]
    assert (lsb["Falsos positivos"] == f"{n}/{n}").all()
    assert (dct["Falsos positivos"] == f"0/{n}").all()
    assert {"Taxa de detecção", "Taxa de falsos positivos", "IC 95% FP (Wilson)"} <= set(t.columns)


def test_confusao_conta_e_metricas():
    res, _, limpas = _sinteticos(n_por_categoria=4)          # 12 estego por taxa e 12 limpas
    res.loc[res.tecnica == "lsb", "spa_carga"] = 0.0
    lsb_r = res.index[res.tecnica == "lsb"]
    res.loc[lsb_r[res.loc[lsb_r, "taxa"].eq("t05")][:9], "spa_carga"] = 0.5   # 9 de 12 detectadas
    limpas.loc[limpas.tecnica == "lsb", "spa_carga"] = 0.0
    limpas.loc[limpas.index[limpas.tecnica == "lsb"][:3], "spa_carga"] = 0.5  # 3 de 12 limpas acusadas
    t = tabela_confusao(res, limpas, CFG)
    lin = t[(t["Técnica"] == analise.ROTULO["lsb"]) & (t["Taxa"] == "5%")].iloc[0]
    assert [lin[c] for c in ("VP", "FN", "FP", "VN")] == [9, 3, 3, 9]
    assert lin["Sensibilidade"] == "75,0%" and lin["Especificidade"] == "75,0%"
    assert lin["Taxa de falsos positivos"] == "25,0%"
    assert lin["Acurácia"] == "75,0%" and lin["Precisão"] == "75,0%"
    # os negativos são os mesmos em todas as taxas
    assert (t[t["Técnica"] == analise.ROTULO["lsb"]]["FP"] == 3).all()


def test_curva_com_quatro_pontos_por_tecnica(tmp_path):
    res, _, limpas = _sinteticos()
    curva = curva_deteccao(res, limpas, CFG)
    assert (curva.groupby("tecnica").size() == 4).all()
    assert sorted(curva.fracao.unique()) == [0.01, 0.05, 0.20, 1.00]
    figuras.figura_deteccao(curva, tmp_path, {"lsb": 20.0, "dct": 0.0})
    assert (tmp_path / "deteccao.png").stat().st_size > 0


def test_figura_memoria_sem_memoria_do_processo(tmp_path):
    """Fora do Linux a memória do processo fica vazia: a figura sai mesmo assim."""
    res, _, _ = _sinteticos()
    res["mem_proc_esconder"] = np.nan
    res["mem_proc_extrair"] = np.nan
    figuras.figura_memoria(res, tmp_path)
    assert (tmp_path / "custo_memoria.png").stat().st_size > 0


# --- pares e razão ---------------------------------------------------------

def test_pares_somam_n():
    res, _, _ = _sinteticos()
    res.loc[res.tecnica == "dct", "psnr"] = res.loc[res.tecnica == "lsb", "psnr"].to_numpy()  # empates exatos
    t = tabela_pares(res, CFG)
    assert (t["DCT > LSB"] + t["DCT < LSB"] + t["Empates"] == t["n pares"]).all()
    assert set(t["Métrica"]) == set(METRICAS)
    assert (t[t["Métrica"] == "psnr"]["Empates"] == t[t["Métrica"] == "psnr"]["n pares"]).all()


def test_razao_denominador_invalido_vira_nan():
    lsb = pd.Series({"a": 2.0, "b": 0.0, "c": -1.0, "d": np.nan, "e": 4.0})
    dct = pd.Series({"a": 4.0, "b": 5.0, "c": 5.0, "d": 5.0, "e": 2.0, "f": 1.0})
    r = razao(dct, lsb)
    assert r["a"] == 2.0 and r["e"] == 0.5
    assert r[["b", "c", "d", "f"]].isna().all()
    s = resumo_razao(r)
    assert s["n"] == 2 and s["mediana"] == 1.25


def test_custo_traz_razao_e_n_valido():
    res, _, _ = _sinteticos()
    sel = (res.tecnica == "lsb") & (res.taxa == "t01")
    res.loc[res.index[sel][:2], "tempo_esconder"] = 0.0
    t = analise.tabela_custo(res, CFG)
    linha = t[(t["Métrica"] == "Tempo esconder (ms)") & (t["Taxa"] == "1%")].iloc[0]
    assert linha["n razão válida"] == sel.sum() - 2


# --- CV --------------------------------------------------------------------

def test_cv_ignora_aquecimento():
    _, tempos, _ = _sinteticos()
    antes = tabela_cv_tempo(tempos, CFG)
    tempos.loc[tempos.aquecimento, "tempo_s"] = 1e6        # bloco de aquecimento absurdo
    depois = tabela_cv_tempo(tempos, CFG)
    pd.testing.assert_frame_equal(antes, depois)
    assert len(antes) == 2 * 2 * len(CFG["taxas"])


def test_cv_usa_desvio_amostral():
    tempos = pd.DataFrame({"tecnica": "lsb", "taxa": "t01", "id": "1", "operacao": "esconder",
                           "aquecimento": [True, False, False, False],
                           "tempo_s": [9.0, 1.0, 2.0, 3.0]})
    t = tabela_cv_tempo(tempos, CFG)
    assert t["CV mediano"].iloc[0] == pytest.approx(1.0 / 2.0)


# --- textura e Wilcoxon ----------------------------------------------------

def test_textura_n_30_por_celula():
    res, tempos, limpas = _sinteticos(n_por_categoria=30)
    tabs = tabelas_por_textura(res, tempos, limpas, CFG)
    assert set(tabs) == set(gerar_tabelas(res, tempos, limpas, CFG))
    a = tabs["auc"]
    assert set(a.Textura) == set(analise.CATEGORIAS)
    assert (a["n estego"] == 30).all() and (a["n limpas"] == 30).all()
    assert (tabs["pares"]["n pares"] == 30).all()
    assert (tabs["cv_tempo"]["n imagens"] == 30).all()


def test_analise_completa_sem_wilcoxon(tmp_path):
    res, tempos, limpas = _sinteticos()
    base = tmp_path / "piloto"; base.mkdir()
    res.drop(columns=["tempo_esconder", "tempo_extrair", "cpu_esconder", "cpu_extrair"]) \
       .to_csv(base / "resultados.csv", index=False)
    tempos.to_csv(base / "tempos.csv", index=False)
    limpas.to_csv(base / "limpas.csv", index=False)
    (base / "figuras").mkdir()
    (base / "figuras" / "psnr.png").write_bytes(b"antiga")    # figura de versão anterior
    analise.analisar({**CFG, "caminhos": {"resultados": tmp_path}}, "piloto")
    tabelas = {f.stem for f in (base / "tabelas").glob("*.csv")}
    assert tabelas == {"carga", "custo", "qualidade", "recuperacao", "deteccao", "confusao", "auc", "pares",
                       "cv_tempo"}
    assert {f.stem for f in (base / "tabelas" / "por_textura").glob("*.csv")} == tabelas
    assert {f.name for f in (base / "figuras").iterdir()} == FIGURAS
    assert not any("wilcoxon" in f.name.lower() for f in base.rglob("*"))
    # refazer a análise apaga o que não é mais gerado
    (base / "tabelas" / "velha.csv").write_text("x\n")
    analise.analisar({**CFG, "caminhos": {"resultados": tmp_path}}, "piloto")
    assert not (base / "tabelas" / "velha.csv").exists()


# --- detector de cada técnica: SPA no LSB, qui-quadrado na DCT -------------

def _detectores_discordantes():
    """p_max alto e spa_carga baixa no LSB, e o contrário na DCT: se a análise usasse o detector
    trocado em alguma técnica, os resultados se inverteriam."""
    res, tempos, limpas = _sinteticos()
    lsb_r, dct_r = res.tecnica == "lsb", res.tecnica == "dct"
    lsb_l, dct_l = limpas.tecnica == "lsb", limpas.tecnica == "dct"
    res.loc[lsb_r, ["spa_carga", "p_max"]] = [0.5, 0.0]
    limpas.loc[lsb_l, ["spa_carga", "p_max"]] = [0.0, 1.0]
    limpas.loc[limpas.index[lsb_l][0], "spa_carga"] = 0.02          # uma PNG acima de 0,018
    res.loc[dct_r, ["p_max", "spa_carga"]] = [1.0, 0.0]
    limpas.loc[dct_l, ["p_max", "spa_carga"]] = [0.0, 1.0]
    return res, tempos, limpas


def test_lsb_usa_spa_e_dct_usa_quiquadrado():
    res, tempos, limpas = _detectores_discordantes()
    tabs = gerar_tabelas(res, tempos, limpas, CFG)
    assert "diagnostico_spa" not in tabs
    lsb, dct = analise.ROTULO["lsb"], analise.ROTULO["dct"]
    a, d = tabs["auc"], tabs["deteccao"]
    assert (a[a["Técnica"] == lsb]["AUC"] == 1.0).all()
    assert (a[a["Técnica"] == dct]["AUC"] == 1.0).all()
    assert (a[a["Técnica"] == lsb]["Detector"] == "SPA (carga estimada)").all()
    assert (a[a["Técnica"] == dct]["Detector"] == "qui-quadrado (p_max)").all()
    assert a[a["Técnica"] == lsb]["AUC p janela integral"].isna().all()   # a SPA não tem janelas
    n = int((limpas.tecnica == "lsb").sum())
    assert (d[d["Técnica"] == lsb]["Detectadas"] == f"{n}/{n}").all()
    assert (d[d["Técnica"] == lsb]["Falsos positivos"] == f"1/{n}").all()   # regra > 0,018
    assert (d[d["Técnica"] == dct]["Falsos positivos"] == f"0/{n}").all()
    curva = curva_deteccao(res, limpas, CFG)
    assert (curva.auc == 1.0).all()
    assert set(zip(curva.tecnica, curva.detector)) == {("lsb", "spa"), ("dct", "quiquadrado")}


def test_detector_por_tecnica():
    from deteccao import detector
    assert detector(CFG, "lsb")["score"] == "spa_carga"
    assert detector(CFG, "dct")["score"] == "p_max"
    assert detector(CFG, "lsb")["acusa"](0.019) and not detector(CFG, "lsb")["acusa"](0.018)
    assert detector(CFG, "dct")["acusa"](0.95) and not detector(CFG, "dct")["acusa"](0.949)
    with pytest.raises(ValueError):
        detector(CFG, "rs")
