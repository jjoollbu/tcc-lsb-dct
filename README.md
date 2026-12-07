# LSB × DCT: ocultação de dados sintéticos em imagens

Código e dados do TCC "Análise experimental de técnicas esteganográficas baseadas em LSB e DCT
aplicadas à ocultação de dados sintéticos em imagens digitais" (UNIFACS, 2026).

Duas técnicas escondem o mesmo artefato simulado e inerte (bytes pseudoaleatórios, sem código
executável) nas mesmas imagens da BOSSBase 1.01:

- **LSB** no domínio espacial, com a estego gravada em PNG;
- **DCT** (regra Jsteg na banda de média frequência) em JPEG com qualidade 95.

A carga é uma **fração da capacidade de cada técnica**, calculada imagem por imagem: 1%, 5%, 20%
e 100%. As técnicas são comparadas em custo (tempo, CPU e memória), qualidade (PSNR, SSIM e MSE),
recuperação (SHA-256 e taxa de erro de bits) e detectabilidade. Cada técnica é avaliada pelo
detector clássico do seu domínio: o LSB pela análise de pares de amostras (SPA) de Dumitrescu, Wu
e Wang (2003) e a DCT pelo ataque qui-quadrado de Westfeld e Pfitzmann (2000); ver
[Detectores](#detectores).

## Resultados

Experimento com 90 imagens × 2 técnicas × 4 taxas = 720 combinações, coletado em 6 de dezembro de
2026 no contêiner, com o código do commit `d54d520` (os commits seguintes mudam só comentários,
documentação e o `.dockerignore`). As 720 mensagens foram recuperadas sem erro, e a verificação
independente registrou 269 de 269 conferências corretas (`results/experimento/verificacao.txt`).

| Medida (mediana entre as 90 imagens) | 1% | 5% | 20% | 100% |
|---|---|---|---|---|
| Tempo de ocultação (ms): LSB / DCT | 0,009 / 0,468 | 0,010 / 0,473 | 0,014 / 0,485 | 0,037 / 0,566 |
| Razão DCT/LSB do tempo de ocultação, por imagem | 53,6 | 47,9 | 34,5 | 14,9 |
| PSNR (dB): LSB / DCT | 71,16 / 68,53 | 64,15 / 61,49 | 58,13 / 55,29 | 51,14 / 48,00 |
| AUC: SPA no LSB / qui-quadrado na DCT | 0,716 / 0,861 | 0,954 / 0,972 | 0,998 / 0,996 | 1,000 / 1,000 |

Nas capas limpas, a SPA acusou 15 das 90 PNG (16,7%) e o qui-quadrado, nenhuma das 90 JPEG.

Pelo critério definido antes da coleta, a hipótese foi **sustentada** no custo (DCT mais lenta em
90 de 90 imagens, em todas as taxas e nas duas operações) e na distorção (PSNR menor na DCT nas
quatro taxas e em 75 a 79 dos 90 pares) e **parcialmente sustentada** na detectabilidade (AUC do
LSB maior só em 20%, empate em 100% e DCT mais separável em 1% e 5%).

As tabelas completas ficam em `results/experimento/tabelas/` e as figuras em
`results/experimento/figuras/`.

## Como reproduzir

O roteiro vai do ambiente até as figuras. Os passos 1 e 2 são feitos uma vez; os passos 4 a 6
geram os resultados.

### 1. Preparar o ambiente

Requer **Python 3.12.16**.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q                # não precisa de imagens
```

Todos os testes devem passar antes de seguir.

### 2. Preparar as imagens

As imagens não vão para o Git. Baixe a BOSSBase 1.01 (10.000 imagens `.pgm` de 512 × 512 em tons
de cinza) e coloque os arquivos em `dataset/imagens/`. Depois:

```bash
python scripts/selecionar_imagens.py   # sorteio das 120 imagens (90 de experimento, 30 de piloto)
python scripts/preparar_capas.py       # capas PNG e JPEG em dataset/capas/ + manifest.csv
```

Confira com `git status` que `dataset/selecao.csv` e `dataset/manifest.csv` **não mudaram**: o
sorteio e as capas são determinísticos e devem sair idênticos aos versionados. A coleta também
confere o SHA-256 de cada capa contra o manifesto antes de começar.

### 3. Entrar no contêiner

O piloto e o experimento rodam no contêiner. A memória física do processo só é medida no Linux
(inclusive WSL2 e Docker); fora dele, essas colunas ficam vazias e o painel correspondente da
figura de memória sai sem dados.

```bash
docker compose up -d --build
docker exec -it tcc_runner bash      # os comandos dos passos 4 a 6 rodam aqui dentro
```

### 4. Piloto

Confere o fluxo completo com as imagens reservadas para o piloto, antes do experimento.

```bash
python run.py piloto
```

- Roda as 30 imagens de piloto (`[piloto] imagens_por_categoria = 10`, 10 por categoria de
  textura), 240 combinações. Para um teste mais rápido do fluxo, reduza o valor (por exemplo, `3`
  dá 9 imagens).
- Na máquina usada no desenvolvimento, as 240 combinações levaram cerca de 14 minutos.
- Confira em `results/piloto/tabelas/`: `recuperacao` com todas as mensagens recuperadas,
  `cv_tempo` com coeficientes de variação baixos, e `auc` e `deteccao`.

### 5. Experimento

```bash
python run.py experimento          # 90 imagens × 2 técnicas × 4 taxas = 720 combinações
```

- Pelo tempo do piloto, leva cerca de 45 minutos; o tempo real depende da máquina.
- A coleta grava o commit do código em cada linha e em `ambiente.json`. Se houver alterações sem
  commit em `src/`, `config.toml` ou `run.py`, o commit sai com o sufixo `+alteracoes` e
  `ambiente.json` lista os arquivos alterados. Isso só registra; não impede a execução.
- Se for interrompida, rode o mesmo comando de novo: ela retoma de onde parou, sem repetir as
  combinações já gravadas.
- Para recomeçar do zero, apague `results/experimento/` antes.

### 6. Tabelas, figuras e verificação

Saem automaticamente ao fim do piloto e do experimento. Para refazê-las a partir dos CSV, sem
coletar de novo:

```bash
python run.py analise experimento  # ou: python run.py analise piloto
```

Depois das tabelas, roda a verificação (`scripts/verificar_resultados.py`), num processo separado
que não importa `src/`. Ela confere a estrutura da coleta (combinações, capas limpas, blocos de
tempo, commit), regera o payload e confere o SHA-256 de cada linha, confere valores previstos pela
teoria (PSNR a partir do MSE, MSE do LSB perto de metade da ocupação, carga estimada pela SPA perto
da fração inserida) e recalcula cada número das tabelas por outro caminho (AUC pelo Mann-Whitney do
SciPy, IC de Wilson pela fórmula). O relatório vai para `results/<modo>/verificacao.txt`; se houver
alguma falha, o comando termina com erro. Também roda sozinha:
`python scripts/verificar_resultados.py experimento`.

### Saídas

Cada modo grava em `results/<modo>/`:

- `ambiente.json` (máquina, bibliotecas e commit) e `ordem_execucao.csv`;
- `verificacao.txt`: o relatório da verificação, uma conferência por linha;
- `limpas.csv`: detectores nas capas sem carga (`spa_carga` nas PNG; `p_max` e
  `p_valor_janela_integral` nas JPEG) e `falso_positivo` pelo detector de cada formato;
- `resultados.csv`: uma linha por imagem × técnica × taxa, com `categoria`, carga, qualidade,
  recuperação, memória, `spa_carga` no LSB e `p_max` e `p_valor_janela_integral` na DCT;
- `tempos.csv`: um bloco cronometrado por linha;
- `tabelas/`: `carga`, `custo` (mediana [IIQ] por técnica e razão DCT/LSB por imagem),
  `qualidade`, `recuperacao`, `deteccao` (detecção no limiar do detector de cada técnica, com os
  falsos positivos do mesmo formato), `auc`, `pares` (DCT acima, abaixo ou igual ao LSB por imagem) e `cv_tempo`, em `.csv`
  e `.md`;
- `tabelas/por_textura/`: as mesmas tabelas por categoria de textura (baixa, média e alta);
- `figuras/`, todas com a ocupação da capacidade no eixo x (escala logarítmica), mediana entre as
  imagens e faixa do intervalo interquartil:
  - `custo_tempo.png`: tempo por chamada para esconder e extrair, com a razão DCT/LSB em cada taxa;
  - `custo_memoria.png`: pico de memória do Python e do processo, para esconder e extrair;
  - `distorcao.png`: PSNR, MSE e SSIM por taxa, e PSNR por bytes inseridos;
  - `deteccao.png`: AUC (estego × capas limpas) e taxa de detecção com IC 95%, com a taxa de falsos
    positivos de cada técnica.

## Parâmetros

Todos ficam em `config.toml`, com a seção do TCC que justifica cada um. Resumo:

| Parâmetro | Valor |
|---|---|
| Semente mestra | 2026 |
| Taxas (fração da capacidade) | 1%, 5%, 20%, 100% |
| Bytes inseridos | piso(fração × capacidade em bits / 8) |
| Payload | primeiros n bytes de um fluxo PCG64 de 32.768 bytes (SHA-256 `c52e2e46…221f91`) |
| JPEG | qualidade 95, estego gravada sem recompressão |
| Detector do LSB | SPA (equação 18, i = 0, j = 30, pares 4-conectados), detectado se a carga estimada > 0,018 |
| Detector da DCT | qui-quadrado, janelas de 1% a 100% da sequência elegível, detectado se p_max ≥ 0,95 |
| Tempo e CPU | `perf_counter` e `process_time`, 35 blocos de 100 chamadas, 5 de aquecimento |
| Memória | pico do `tracemalloc` (Python) e pico físico do processo em subprocesso novo (`psutil` + SO; só no Linux) |
| Estatística | descritiva; detectabilidade pela AUC; detecção no limiar de cada detector com falsos positivos |

### Detectores

| Técnica | Detector | Score | Detectada se |
|---|---|---|---|
| LSB (PNG) | SPA (Dumitrescu; Wu; Wang, 2003) | `spa_carga`, carga estimada | `spa_carga > limiar_spa` (0,018) |
| DCT (JPEG) | qui-quadrado (Westfeld; Pfitzmann, 2000) | `p_max`, maior p entre as janelas | `p_max ≥ limiar` (0,95) |

A definição fica em `src/deteccao.py` e vale para a coleta, as capas limpas e a análise. Os falsos
positivos de cada técnica usam o mesmo detector nas capas limpas do seu formato. A SPA não usa
janelas; por isso, a AUC da janela integral só é calculada para a DCT.

## Estrutura

```
config.toml        parâmetros do experimento
run.py             ponto de entrada (piloto | experimento | analise MODO)
src/               técnicas, métricas, detectores, coleta, análise e figuras
scripts/           sorteio das imagens, preparo das capas e verificação dos resultados
tests/             ida e volta, alteração mínima, capacidade, payload, detectores, memória, análise,
                   SPA e verificações independentes das técnicas, do JPEG, do PNG e do qui-quadrado
dataset/           manifesto e sorteio (as imagens ficam fora do Git)
results/           saídas da coleta e da análise (só os resultados do experimento vão para o Git)
```
