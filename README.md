# LSB × DCT: ocultação de dados sintéticos em imagens

Código e dados do TCC "Análise experimental de técnicas esteganográficas baseadas em LSB e DCT
aplicadas à ocultação de dados sintéticos em imagens digitais" (UNIFACS, 2026).

Duas técnicas escondem o mesmo artefato simulado e inerte (bytes pseudoaleatórios, sem código
executável) nas mesmas imagens da BOSSBase 1.01:

- **LSB** no domínio espacial, com a estego gravada em PNG;
- **DCT** (regra Jsteg na banda de média frequência) em JPEG com qualidade 95.

A carga é uma **fração da capacidade de cada técnica**, calculada imagem por imagem: 1%, 5%, 20%
e 100%. As técnicas são comparadas em custo (tempo, CPU e memória), qualidade (PSNR, SSIM e MSE),
recuperação (SHA-256 e taxa de erro de bits) e detecção pelo ataque qui-quadrado de Westfeld e
Pfitzmann. No LSB, a detecção pode ser feita, em vez disso, pela análise de pares de amostras
(SPA) de Dumitrescu, Wu e Wang (2003); ver [Detector do LSB](#detector-do-lsb-qui-quadrado-ou-spa).

## Resultados

_Preenchido depois da coleta._ As tabelas completas ficam em `results/experimento/tabelas/` e as
figuras em `results/experimento/figuras/`.

## Como reproduzir

Requer **Python 3.12**.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q                # não precisa de imagens
```

As imagens não vão para o Git. Coloque as capas em `dataset/capas/png/` e
`dataset/capas/jpeg/` (ou gere-as a partir da BOSSBase, abaixo). A coleta confere o SHA-256 de
cada capa contra o `dataset/manifest.csv` antes de começar.

**Rode o piloto e o experimento no contêiner.** A memória física do processo só é medida no Linux
(inclusive WSL2 e Docker); fora dele, essas colunas ficam vazias. Os testes rodam em qualquer
sistema.

```bash
docker compose up -d --build
docker exec -it tcc_runner bash      # os comandos abaixo rodam dentro do contêiner
```

```bash
python run.py piloto               # 9 imagens ([piloto] do config), para conferir o fluxo e estimar a duração
python run.py experimento          # 90 imagens × 2 técnicas × 4 taxas = 720 combinações
python run.py analise experimento  # refaz só tabelas e figuras a partir dos CSV
```

Cada modo grava em `results/<modo>/`:

- `ambiente.json`, `ordem_execucao.csv`;
- `limpas.csv` (detectores nas capas sem carga: `p_max`, `p_valor_janela_integral` e `spa_carga`;
  a coluna `falso_positivo` desse arquivo é sempre a do qui-quadrado, e as tabelas recalculam os
  falsos positivos com o detector escolhido em `[deteccao]`);
- `resultados.csv` (uma linha por imagem × técnica × taxa, com `categoria`, `p_max`,
  `p_valor_janela_integral` e `spa_carga`) e `tempos.csv` (um bloco cronometrado por linha);
- `tabelas/`: `carga`, `custo` (mediana [IIQ] por técnica e razão DCT/LSB por imagem),
  `qualidade`, `recuperacao`, `deteccao` (detecção em 0,95 com os falsos positivos do mesmo
  formato), `auc`, `pares` (DCT acima, abaixo ou igual ao LSB por imagem), `cv_tempo` e, com o
  qui-quadrado no LSB, `diagnostico_spa`, em `.csv` e `.md`;
- `tabelas/por_textura/`: as mesmas tabelas por categoria de textura (baixa, média e alta);
- `figuras/`: `psnr.png` e `deteccao_curva.png` (AUC e taxa de detecção por taxa, em escala
  logarítmica).

A coleta recusa rodar com alterações sem commit em `src/`, `config.toml` ou `run.py`, grava o
commit em cada linha e retoma de onde parou se for interrompida. `python run.py analise` não faz
essa verificação: a análise pode ser refeita com o config alterado, sem coletar de novo.

### Gerar as capas a partir da BOSSBase

Com os 10.000 arquivos `.pgm` da BOSSBase 1.01 em `dataset/imagens/`:

```bash
python scripts/selecionar_imagens.py   # sorteio; o selecao.csv deve sair idêntico ao versionado
python scripts/preparar_capas.py       # capas PNG e JPEG + manifest.csv
```

## Parâmetros

Todos ficam em `config.toml`, com a seção do TCC que justifica cada um. Resumo:

| Parâmetro | Valor |
|---|---|
| Semente mestra | 2026 |
| Taxas (fração da capacidade) | 1%, 5%, 20%, 100% |
| Bytes inseridos | piso(fração × capacidade em bits / 8) |
| Payload | primeiros n bytes de um fluxo PCG64 de 32.768 bytes (SHA-256 `c52e2e46…221f91`) |
| JPEG | qualidade 95, estego gravada sem recompressão |
| Detector | qui-quadrado, janelas de 1% a 100% da sequência elegível, detectado se p_max ≥ 0,95 |
| Detector do LSB | qui-quadrado (padrão) ou SPA, detectado se a carga estimada > 0,018 (`[deteccao]`) |
| Tempo e CPU | `perf_counter` e `process_time`, 35 blocos de 100 chamadas, 5 de aquecimento |
| Memória | pico do `tracemalloc` (Python) e pico físico do processo em subprocesso novo (`psutil` + SO; só no Linux) |
| Estatística | descritiva; detectabilidade pela AUC; detecção em 0,95 com falsos positivos |

### Detector do LSB: qui-quadrado ou SPA

A seção `[deteccao]` do `config.toml` escolhe o detector usado na análise do LSB:

- `lsb = "quiquadrado"` (padrão): o LSB é avaliado pelo `p_max`, como a DCT. A estimativa da
  SPA aparece só na tabela `diagnostico_spa` (AUC e detecção da SPA no LSB, por taxa).
- `lsb = "spa"`: a AUC, a tabela de detecção e a figura de curva do LSB usam `spa_carga`, a carga
  estimada pela análise de pares de amostras (Dumitrescu; Wu; Wang, 2003), e a imagem é dada como
  detectada se `spa_carga > limiar_spa` (0,018). Os falsos positivos vêm das mesmas capas PNG.

A coleta grava `spa_carga` nas linhas do LSB e nas capas PNG em qualquer caso (vazia na DCT),
então a escolha só muda a análise. Ela é definida no piloto, antes do experimento.

### Testar a SPA no piloto

1. Entre no contêiner: `docker compose up -d --build` e `docker exec -it tcc_runner bash`.
2. Para comparar com mais capas limpas, use `[piloto] imagens_por_categoria = 10` (as 30 imagens
   de piloto, 240 combinações) e faça commit antes de rodar. Com o valor padrão (3), a comparação
   usa só 9 capas limpas.
3. Com `[deteccao] lsb = "quiquadrado"` (padrão), rode `python run.py piloto`. A tabela
   `results/piloto/tabelas/diagnostico_spa.md` mostra a AUC e a detecção da SPA no LSB, por taxa;
   as tabelas `auc` e `deteccao` mostram o qui-quadrado nas mesmas imagens.
4. Para ver a análise inteira com a SPA, troque para `lsb = "spa"` e rode
   `python run.py analise piloto`. Não é preciso coletar de novo: `spa_carga` já está nos CSV, e a
   análise refeita apaga as tabelas e figuras antigas.
5. Antes do experimento, fixe a escolha em `lsb` e faça commit: a coleta recusa rodar com o
   config alterado sem commit.

## Estrutura

```
config.toml        parâmetros do experimento
run.py             ponto de entrada
src/               técnicas, métricas, detector, coleta e análise
scripts/           sorteio das imagens e preparo das capas (rodam uma vez)
tests/             ida e volta, alteração mínima, capacidade, payload, detectores, memória, análise,
                   SPA e verificações independentes das técnicas, do JPEG, do PNG e do qui-quadrado
dataset/           manifesto e sorteio (as imagens ficam fora do Git)
results/           saídas da coleta e da análise
```
