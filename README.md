# Trabalho de MPI — Multiplicação de matrizes

**INF01008 - Programação Paralela - UFRGS - 2026/2**

Aluno: **Leonardo Rocha dos Santos - 00341831**

Comparação de três implementações de multiplicação de matrizes quadradas de `double`: sequencial, MPI gerada por IA e MPI otimizada. A metodologia e a análise dos resultados no Hype estão em `Relatório.pdf`.

## Arquivos

- `matmul_seq.c`, `matmul_mpi.c` e `matmul_mpi_optimized.c`: fontes das três versões.
- `prompts.txt`: registro do prompt utilizado.
- `Makefile`: compilação das versões e dos executáveis instrumentados.
- `experiments/`: scripts de coleta, análise, gráficos e submissão Slurm; `archive/` contém instrumentação histórica.
- `results/`: medições, resumos, metadados e logs dos experimentos.

## Compilação e execução

São necessários GCC, MPI com `mpicc` e `make`. Os experimentos usam Python 3.9+, R com `Rscript` e suporte a PNG e SVG; no Hype, também exigem Slurm e `srun`.

```bash
make all
./build/matmul_seq 512
mpirun -np 4 ./build/matmul_mpi 512
mpirun -np 4 ./build/matmul_mpi_optimized 512
```

Cada programa aceita `N [output.bin]` e imprime o tempo e um checksum. O arquivo opcional contém `N × N` valores `double` em ordem de linhas e no formato binário nativo. `make all` gera os executáveis em `build/` com `-O3 -std=c11 -Wall -Wextra -Wpedantic`; `make clean` os remove. No PCAD, execute as medições em nodos de computação via Slurm.

## Experimento principal no Hype

O job **843126** testou `N = 256, 512, 1024`, com 1, 2, 4 e 8 processos em um nodo e 2, 4 e 8 processos em dois nodos: 45 configurações, com cinco medições cada. Antes da coleta, as matrizes completas das versões MPI foram validadas contra a sequencial; durante as medições, verificou-se o checksum.

Na raiz do projeto, após carregar as ferramentas no PCAD:

```bash
export SIZES=256,512,1024
export PROCESSES=1,2,4,8
export NODES=1,2
export REPETITIONS=5
export SRUN_OPTIONS=--mpi=pmix
export OMPI_MCA_pml=ob1
export OMPI_MCA_btl=self,vader,tcp
sbatch --time=00:10:00 experiments/slurm.sh
```

O script solicita dois nodos exclusivos, compila, valida, mede, analisa e gera gráficos. Dez minutos são uma estimativa. As opções MPI reproduzem a configuração usada no experimento, sem garantir que seja a melhor em outra instalação.

Acompanhe com `squeue -j ID` e `sacct -j ID --format=JobID,State,ExitCode,Elapsed,NodeList`, substituindo `ID` pelo número do job. Confira também `matmul-ID.out` e `matmul-ID.err`. Em `results/job-ID/`, `COMPLETE` indica o fim da coleta e `FINISHED` o fim da análise e dos gráficos.

Os dados do job estão em `results/job-843126/`: `raw.csv` contém as medições; `summary.csv`, as médias, desvios e speedups; `comparison.csv`, os ganhos; `logs/`, as saídas individuais; `figures/`, os gráficos; e `metadata.json`, os parâmetros, ambiente, receita de compilação e hashes. O `Makefile` usado no job era anterior ao atual; sua receita está nos metadados.

Para refazer a análise e os gráficos sem sobrescrever os originais, copie o diretório de resultados e execute:

```bash
python3 experiments/analyze.py CAMINHO_DA_COPIA
Rscript experiments/plot.R CAMINHO_DA_COPIA
```

## Diagnósticos de fases e afinidade

Os jobs **843149** e **843301** avaliaram `N = 1024`, quatro e oito processos, um e dois nodos e cinco repetições por configuração. O primeiro mediu as fases por rank; o segundo comparou a afinidade do ambiente com a fixação da thread principal de cada rank em uma CPU lógica de núcleo físico distinto. Os dados estão em `results/phases-job-843149/` e `results/affinity-job-843301/`.

Para executar os diagnósticos com a instrumentação atual, mantenha as variáveis MPI anteriores e use:

```bash
export SIZES=1024
export NODES=1,2
export PROCESSES=4,8
export REPETITIONS=5
sbatch --time=00:10:00 experiments/slurm_phases.sh
# Após a conclusão do primeiro job:
sbatch --time=00:10:00 experiments/slurm_affinity.sh
```

As saídas ficam em `results/phases-job-ID/` e `results/affinity-job-ID/`, com logs Slurm `matmul-fases-ID.out`/`.err` e `matmul-afinidade-ID.out`/`.err`. `COMPLETE` indica o fim da validação, coleta e resumo. Não execute jobs simultaneamente na mesma cópia, pois eles recompilam em `build/`.

Para reconstruir a instrumentação usada no job **843149**, restaure os arquivos históricos abaixo em **uma cópia separada do projeto** e submeta `experiments/slurm_phases.sh` com as variáveis acima:

```bash
cp experiments/archive/job-843149/Makefile.txt Makefile
cp experiments/archive/job-843149/matmul_mpi_phases.c.txt experiments/matmul_mpi_phases.c
cp experiments/archive/job-843149/run_phases.py.txt experiments/run_phases.py
```

Os arquivos históricos correspondem aos hashes do job; a instrumentação atual foi usada no 843301. Novas alocações podem produzir tempos diferentes.

## Interpretação dos tempos

O tempo MPI inclui broadcast, distribuição, cálculo e coleta; inicialização, alocação e transposição ficam fora da medição. O sequencial mede apenas a multiplicação e acessa `B` por colunas. Assim, o speedup sobre o sequencial também reflete diferenças de acesso à memória e de região cronometrada. O ganho entre as duas versões MPI é `tempo médio MPI de referência / tempo médio MPI otimizada`, usando a mesma região medida. Tempos em coletivos podem incluir espera por outros processos.
