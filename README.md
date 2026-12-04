# Trabalho de MPI — Multiplicação de matrizes

**INF01008 - Programação Paralela - UFRGS - 2026/2**

Aluno: **Leonardo Rocha dos Santos - 00341831**

Este projeto compara três implementações de **multiplicação de matrizes quadradas** de `double`: uma sequencial, uma MPI gerada por IA e uma MPI otimizada. O relatório descreve a aplicação, a otimização, a metodologia e a análise dos resultados obtidos na partição Hype do PCAD.

## Arquivos

- `matmul_seq.c`: implementação sequencial, usada como referência de corretude e desempenho.
- `matmul_mpi.c`: implementação MPI de referência gerada por IA.
- `matmul_mpi_optimized.c`: implementação MPI com otimização no cálculo local.
- `prompts.txt`: registro do prompt utilizado.
- `Makefile`: compilação das versões e dos executáveis instrumentados.
- `experiments/`: scripts de coleta, análise, gráficos e submissão Slurm; contém também versões históricas da instrumentação em `archive/`.
- `results/`: dados brutos, resumos, metadados e logs das coletas.
- `Relatório.pdf`: descrição e análise dos experimentos.

## Requisitos e compilação

Para compilar, são necessários GCC, uma implementação MPI com `mpicc` e o utilitário `make`. Os scripts de experimentos usam Python 3.9 ou superior. Para gerar os gráficos, são necessários `Rscript` e suporte aos dispositivos gráficos PNG e SVG do R. Para os jobs no Hype, também são necessários Slurm, `srun` e os recursos da partição `hype`.

Na raiz do projeto:

```bash
make all
```

Os executáveis são gerados em `build/`. Por padrão, a compilação usa `-O3 -std=c11 -Wall -Wextra -Wpedantic`; as flags podem ser alteradas com a variável `CFLAGS` do `make`. Para remover os executáveis gerados, use `make clean`.

## Execução das implementações

Cada programa recebe `N [output.bin]`, em que `N` é a ordem da matriz. O segundo argumento é opcional: quando informado, o resultado é gravado como `N × N` valores `double` em ordem de linhas, no formato binário nativo da máquina. Todos imprimem a dimensão, o tempo e um checksum; as versões MPI também imprimem o número de processos.

Exemplo de execução local com `N = 512`:

```bash
./build/matmul_seq 512
mpirun -np 4 ./build/matmul_mpi 512
mpirun -np 4 ./build/matmul_mpi_optimized 512
```

Os programas geram as mesmas entradas determinísticas. Na versão MPI, o processo 0 difunde `B` transposta, distribui linhas de `A` e reúne as linhas calculadas de `C`. A otimização calcula quatro elementos da mesma linha de `C` simultaneamente. No PCAD, execute as medições nos nodos de computação por meio do Slurm.

## Experimento principal no Hype

O job **843126** avaliou `N = 256, 512, 1024`, com 1, 2, 4 e 8 processos em um nodo e 2, 4 e 8 processos em dois nodos. Foram 45 configurações, com cinco medições cada. Antes da coleta, as matrizes completas das configurações MPI foram comparadas elemento a elemento com a saída sequencial; durante as medições, foi conferido o checksum.

Após carregar as ferramentas necessárias no PCAD, execute na raiz do projeto:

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

O script solicita dois nodos exclusivos, compila as três versões, executa as validações e medições, calcula os resumos e gera os gráficos. A ordem das configurações é embaralhada em cada repetição. O limite de dez minutos é uma estimativa e pode precisar de ajuste. As opções MPI reproduzem a configuração registrada no job, mas não garantem ser a melhor configuração disponível em outra instalação.

Anote o ID retornado e acompanhe a execução:

```bash
squeue -j ID
sacct -j ID --format=JobID,State,ExitCode,Elapsed,NodeList
cat matmul-ID.err
tail -n 30 matmul-ID.out
```

Substitua `ID` pelo número do job. O resultado é criado em `results/job-ID/`: `COMPLETE` indica o fim da coleta; `FINISHED`, o fim também da análise e da geração dos gráficos. `raw.csv` contém as medições individuais; `summary.csv`, as médias, desvios padrão e speedups; `comparison.csv`, os ganhos entre as versões MPI. Os comandos e saídas individuais estão em `logs/`, os gráficos em `figures/` e os parâmetros, ambiente, receita de compilação e hashes em `metadata.json`.

Para refazer apenas a análise e os gráficos, execute os comandos abaixo em **uma cópia** do diretório de resultados, pois eles sobrescrevem os respectivos arquivos de saída:

```bash
python3 experiments/analyze.py CAMINHO_DA_COPIA
Rscript experiments/plot.R CAMINHO_DA_COPIA
```

O job 843126 registrou um `Makefile` anterior ao atual; a receita de compilação usada está em `results/job-843126/metadata.json`. Os fontes e scripts principais correspondem aos hashes registrados no job.

## Diagnósticos de fases e afinidade

O relatório também apresenta os jobs **843149** e **843301**, com `N = 1024`, quatro e oito processos, um e dois nodos e cinco repetições por configuração. Eles usam executáveis instrumentados separados para medir as fases por rank; suas medições complementam o experimento principal. O tempo dentro de um coletivo pode incluir espera por outros processos e não mede apenas a transferência de dados.

Para executar os diagnósticos com a instrumentação atual, mantenha as variáveis MPI da seção anterior e, na raiz do projeto, use:

```bash
export SIZES=1024
export NODES=1,2
export PROCESSES=4,8
export REPETITIONS=5
sbatch --time=00:10:00 experiments/slurm_phases.sh
# Aguarde a conclusão do primeiro job antes de submeter o segundo.
sbatch --time=00:10:00 experiments/slurm_affinity.sh
```

O primeiro script coleta tempos de fases; o segundo compara a afinidade do ambiente (`baseline`) com uma política que fixa a thread principal de cada rank a uma CPU lógica de um núcleo físico distinto (`pinned`). As coletas usam, respectivamente, `results/phases-job-ID/` e `results/affinity-job-ID/`; os logs Slurm usam os prefixos `matmul-fases-ID` e `matmul-afinidade-ID`. O arquivo `COMPLETE` indica que a validação, a coleta e o resumo terminaram. Confira também o estado Slurm e os arquivos `.err` de cada job.

Em cada diretório, `raw.csv` registra as medições por rank, `runs.csv` resume cada execução e `summary.csv` reúne as estatísticas. No diagnóstico de afinidade, `affinity_runs.csv` registra possíveis sobreposições de máscaras e `affinity_comparison.csv` compara as duas políticas. A sobreposição de máscaras não comprova uso simultâneo do mesmo núcleo.

A instrumentação evoluiu após o job 843149. Para reconstruir a versão histórica desse diagnóstico, use **uma cópia separada do projeto** e, na raiz dessa cópia, restaure os três arquivos arquivados antes de submeter `experiments/slurm_phases.sh` com as variáveis acima:

```bash
cp experiments/archive/job-843149/Makefile.txt Makefile
cp experiments/archive/job-843149/matmul_mpi_phases.c.txt experiments/matmul_mpi_phases.c
cp experiments/archive/job-843149/run_phases.py.txt experiments/run_phases.py
```

Esses arquivos históricos correspondem aos hashes registrados na coleta 843149. A instrumentação atual é a usada no job 843301. As execuções em novas alocações podem produzir tempos diferentes dos registrados. Não execute jobs deste projeto simultaneamente na mesma cópia: eles recompilam os executáveis em `build/`.

## Dados apresentados no relatório

- `results/job-843126/`: comparação principal das três versões, incluindo dados individuais e gráficos.
- `results/phases-job-843149/`: diagnóstico de fases com a instrumentação histórica.
- `results/affinity-job-843301/`: comparação entre as políticas de afinidade.

O tempo MPI é o maior tempo local entre os ranks para broadcast, distribuição, cálculo e coleta; inicialização, alocação e transposição estão fora da região medida. O sequencial mede apenas a multiplicação e acessa `B` por colunas. Assim, o speedup sobre o sequencial também reflete diferenças de acesso à memória e de região cronometrada. A comparação entre as duas versões MPI utiliza a mesma região medida e calcula o ganho como `tempo médio MPI de referência / tempo médio MPI otimizada`.