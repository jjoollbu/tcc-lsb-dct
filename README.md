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
documentação e o `.dockerignore`). As 720 mensagens foram recuperadas sem erro (hash SHA-256
idêntico e taxa de erro de bit zero), e a verificação independente registrou 269 de 269
conferências corretas (`results/experimento/verificacao.txt`).

Em todas as tabelas abaixo, os valores são a mediana entre as 90 imagens; as razões DCT/LSB são
calculadas em cada imagem e depois resumidas pela mediana. Na mesma ocupação, a DCT recebe menos
bytes que o LSB: 45, 229, 916 e 4.586 bytes em mediana, contra 327, 1.638, 6.553 e 32.768 no LSB
(`tabelas/carga.md`).

### Custo computacional

![Tempo por chamada do LSB e da DCT](results/experimento/figuras/custo_tempo.png)

| Tempo por chamada (ms) | 1% | 5% | 20% | 100% |
|---|---|---|---|---|
| Ocultação: LSB / DCT | 0,009 / 0,468 | 0,010 / 0,473 | 0,014 / 0,485 | 0,037 / 0,566 |
| Razão DCT/LSB na ocultação | 53,6 | 47,9 | 34,5 | 14,9 |
| Extração: LSB / DCT | 0,002 / 0,256 | 0,002 / 0,264 | 0,005 / 0,265 | 0,018 / 0,298 |
| Razão DCT/LSB na extração | 154,2 | 107,6 | 52,5 | 16,0 |

A DCT foi mais lenta em 90 de 90 imagens, em todas as taxas e nas duas operações. A razão cai com
a taxa porque o custo da DCT é quase fixo (ela percorre a banda dos 4.096 blocos a cada chamada),
enquanto o do LSB cresce com os bytes inseridos. O tempo de CPU teve as mesmas medianas. O
coeficiente de variação mediano do tempo ficou entre 0,045 e 0,065 na DCT e entre 0,076 e 0,174 no
LSB, cujas operações duram poucos microssegundos (`tabelas/cv_tempo.md`).

![Pico de memória do Python e do processo](results/experimento/figuras/custo_memoria.png)

| Pico de memória (KiB) | LSB, de 1% a 100% | DCT, de 1% a 100% |
|---|---|---|
| Python (tracemalloc), ocultação | 264 a 769 | 1.011 a 1.082 |
| Python (tracemalloc), extração | 8 a 320 | 599 a 638 |
| Processo (pico físico), ocultação | 324 a 1.120 | 1.252 a 1.426 |
| Processo (pico físico), extração | 72 a 380 | 1.148 a 1.282 |

A DCT teve pico maior em todos os pares, exceto no pico físico da ocultação em 100%, em que o LSB
ficou acima em 7 das 90 imagens. Nenhum terceiro quartil passou de 1.529 KiB (`tabelas/custo.md`).

### Qualidade perceptual

![Distorção por taxa de ocupação e PSNR por bytes inseridos](results/experimento/figuras/distorcao.png)

| Métrica | 1% | 5% | 20% | 100% |
|---|---|---|---|---|
| PSNR (dB): LSB / DCT | 71,16 / 68,53 | 64,15 / 61,49 | 58,13 / 55,29 | 51,14 / 48,00 |
| MSE: LSB / DCT | 0,0050 / 0,0091 | 0,0250 / 0,0462 | 0,1000 / 0,1922 | 0,5001 / 1,0298 |
| SSIM: LSB / DCT | 0,99999 / 0,99997 | 0,99974 / 0,99973 | 0,99882 / 0,99900 | 0,99538 / 0,99498 |
| Pares com PSNR menor na DCT | 75/90 | 75/90 | 78/90 | 79/90 |

Na mesma ocupação, o LSB distorceu menos que a DCT em PSNR e MSE, e a diferença aumenta por byte
inserido. O MSE do LSB ficou igual à metade da fração ocupada, como prevê a teoria. Os pares em que
a DCT teve PSNR maior estão todos nas imagens de baixa textura, em que ela recebe menos bytes. O
SSIM ficou próximo de 1 nas duas técnicas, sem direção única nos pares (`tabelas/qualidade.md`,
`tabelas/pares.md` e `tabelas/por_textura/`).

### Detectabilidade

![AUC e detecção no limiar de cada detector](results/experimento/figuras/deteccao.png)

| Par técnica + detector | 1% | 5% | 20% | 100% |
|---|---|---|---|---|
| AUC: SPA no LSB | 0,716 | 0,954 | 0,998 | 1,000 |
| AUC: qui-quadrado na DCT | 0,861 | 0,972 | 0,996 | 1,000 |
| Detectadas no limiar: SPA no LSB | 34/90 | 88/90 | 90/90 | 90/90 |
| Detectadas no limiar: qui-quadrado na DCT | 13/90 | 40/90 | 72/90 | 88/90 |

A AUC, que não depende de limiar, é a medida principal. A DCT foi mais separável em 1% e 5%, o
LSB em 20%, e as duas chegaram a 1,000 em 100%. Nas capas limpas, a SPA acusou 15 das 90 PNG
(16,7%, IC 95% de Wilson [10,4; 25,7]), compatível com os 13,79% relatados por Dumitrescu, Wu e
Wang (2003) com o mesmo limiar; o qui-quadrado não acusou nenhuma das 90 JPEG ([0,0; 4,1]). Os
falsos positivos da SPA cresceram com a textura: 1, 5 e 9 das 30 capas de baixa, média e alta
textura (`tabelas/auc.md`, `tabelas/deteccao.md` e `tabelas/por_textura/deteccao.md`).

No limiar de cada detector, a matriz de confusão usa como positivos as 90 imagens estego da taxa
e como negativos as mesmas 90 capas limpas do formato em todas as taxas (`tabelas/confusao.md`):

| Par técnica + detector | Taxa | VP | FN | FP | VN | Sensibilidade | Especificidade | Acurácia | Precisão |
|---|---|---|---|---|---|---|---|---|---|
| SPA no LSB | 1% | 34 | 56 | 15 | 75 | 37,8% | 83,3% | 60,6% | 69,4% |
| | 5% | 88 | 2 | 15 | 75 | 97,8% | 83,3% | 90,6% | 85,4% |
| | 20% | 90 | 0 | 15 | 75 | 100,0% | 83,3% | 91,7% | 85,7% |
| | 100% | 90 | 0 | 15 | 75 | 100,0% | 83,3% | 91,7% | 85,7% |
| Qui-quadrado na DCT | 1% | 13 | 77 | 0 | 90 | 14,4% | 100,0% | 57,2% | 100,0% |
| | 5% | 40 | 50 | 0 | 90 | 44,4% | 100,0% | 72,2% | 100,0% |
| | 20% | 72 | 18 | 0 | 90 | 80,0% | 100,0% | 90,0% | 100,0% |
| | 100% | 88 | 2 | 0 | 90 | 97,8% | 100,0% | 98,9% | 100,0% |

A taxa de falsos positivos é 1 − especificidade (16,7% na SPA e 0,0% no qui-quadrado). Acurácia e
precisão dependem da proporção de uma imagem estego para uma capa limpa usada aqui; sensibilidade e
especificidade, não.

A comparação é entre pares técnica + detector, e o qui-quadrado lê os coeficientes na ordem da
inserção (análise informada). Calculado sobre a sequência inteira, sem usar essa ordem, ele teve
AUC de 0,515 em 1%.

### Hipótese

Pelo critério definido antes da coleta (Seção 3.8 do TCC), a hipótese foi:

| Parte | Avaliação |
|---|---|
| A DCT tem maior tempo de processamento que o LSB | **Sustentada**: DCT mais lenta em 90 de 90 imagens, nas quatro taxas e nas duas operações |
| A DCT produz maior distorção perceptual que o LSB | **Sustentada**: PSNR menor na DCT nas quatro taxas, na mediana e em 75 a 79 dos 90 pares |
| O par LSB + SPA é mais detectável que o par DCT + qui-quadrado | **Parcialmente sustentada**: AUC do LSB maior só em 20%, empate em 100% e DCT mais separável em 1% e 5% |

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
  falsos positivos do mesmo formato), `confusao` (VP, FN, FP, VN, sensibilidade,
  especificidade, taxa de falsos positivos, acurácia e precisão no limiar), `auc`, `pares` (DCT acima, abaixo ou igual ao LSB por imagem) e `cv_tempo`, em `.csv`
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

## Teste preliminar

Os resultados do teste preliminar com 30 imagens de piloto (10 por categoria de textura), avaliando o teste de qui-quadrado tanto no LSB quanto na DCT e o diagnóstico comparativo com a SPA, estão versionados no ramo e na tag `teste-preliminar` (a partir do commit `52e0815`, com configuração registrada no commit `4bbf8e0`).

Para reproduzir:

```bash
git switch teste-preliminar
mv results/piloto results/piloto_versionado   # senão a coleta retoma a partir dos resultados versionados
docker compose up -d
docker exec -it tcc_runner python run.py piloto
```

As imagens precisam estar em `dataset/imagens/`, como no experimento. Com as sementes fixas, detecção,
qualidade e recuperação saem iguais às versionadas; só os tempos mudam.
