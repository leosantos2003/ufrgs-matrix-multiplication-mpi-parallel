# Multiplicação de matrizes: sequencial e MPI

Projeto de Programação Paralela que compara três implementações para matrizes quadradas de `double`: `matmul_seq.c`, `matmul_mpi.c` (referência gerada por IA) e `matmul_mpi_optimized.c`. O experimento valida as matrizes completas, mede as três versões e compara diretamente as duas versões MPI.

## Compilação e uso local

Requisitos: GCC, MPI (`mpicc` e `mpirun`), Python 3.9 ou superior e R com suporte a PNG e SVG. No PCAD, compile e execute em nodos de computação, por meio do Slurm.

```bash
make all
./build/matmul_seq 512
mpirun -np 4 ./build/matmul_mpi 512
mpirun -np 4 ./build/matmul_mpi_optimized 512
```

Cada programa aceita `N [output.bin]`; o arquivo opcional contém a matriz completa em `double`. Os tempos MPI incluem broadcast, distribuição, cálculo e coleta; o sequencial mede somente a multiplicação. A inicialização e a transposição de `B` estão fora da região medida.

O rank 0 inicializa as matrizes de forma determinística, distribui as linhas de `A` e difunde `B` transposta. Cada processo calcula suas linhas e o rank 0 reúne o resultado. A versão otimizada calcula quatro elementos da mesma linha simultaneamente, reutilizando os elementos de `A`; a distribuição e os coletivos são iguais aos da referência MPI.

## Resultado no Hype

O job **843126** concluiu a comparação das três versões em um e dois nodos, com cinco repetições por configuração. A versão otimizada foi mais rápida em média nas 21 configurações MPI, com ganhos de 1,037× a 3,021× sobre a referência; para alguns casos, o ganho foi pequeno e a escalabilidade em dois nodos piorou com oito processos. Os resultados e sua análise constam em [`RELATORIO.md`](RELATORIO.md); os dados do job estão em `results/job-843126/`, diretório ignorado pelo Git.

O speedup sobre o sequencial combina efeitos de paralelismo, comunicação, acesso à memória e diferenças entre as regiões cronometradas. O ganho entre as duas versões MPI usa a mesma região medida em ambas e é calculado como `tempo médio MPI referência / tempo médio MPI otimizada`.

## Reproduzir o experimento no Hype

Na raiz da cópia atualizada do projeto no PCAD, após carregar os módulos GCC, Open MPI, Python e R necessários no seu ambiente:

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

O job usa dois nodos exclusivos e até oito processos por nodo. A grade tem 45 configurações (3 sequenciais e 21 para cada versão MPI), com cinco medições por configuração. Antes das medições, cada configuração MPI é validada elemento a elemento contra o sequencial. As execuções são embaralhadas dentro de cada repetição. Dez minutos são uma estimativa, não uma garantia; consulte o limite da partição e aumente se necessário. As opções TCP reproduzem a configuração registrada nos pilotos, sem comprovar que seja a melhor rede disponível.

Acompanhe com `squeue -j ID`; ao terminar, consulte `sacct -j ID`, `matmul-ID.out` e `matmul-ID.err`. Em `results/job-ID/`, `COMPLETE` indica que a coleta terminou e `FINISHED` indica que análise e gráficos também terminaram. `raw.csv` contém os dados individuais, `summary.csv` as médias, desvios e speedups sobre o sequencial, e `comparison.csv` o ganho `tempo médio MPI referência / tempo médio MPI otimizada`. As figuras e os logs ficam em `figures/` e `logs/`; `metadata.json` registra parâmetros, ambiente e hashes dos arquivos.

Os dados em `results/` e os logs Slurm são ignorados pelo Git: copie-os e preserve-os com o código exato usado. Evite jobs simultâneos na mesma cópia, pois o script recompila em `build/`.

## Investigar os gargalos

Os executáveis instrumentados medem broadcast, distribuição, cálculo aproximado e coleta por rank. O job **843149** identificou aumento nos tempos de broadcast e distribuição com oito processos em dois nodos; o job **843277** registrou máscaras amplas de afinidade. No job **843301**, a fixação testada a núcleos físicos distintos não melhorou os tempos médios nem eliminou a degradação. Esses diagnósticos complementam, sem substituir, os dados do job 843126. Os tempos dos coletivos podem incluir espera por outros ranks e não isolam o custo de transferência de rede. O resultado da fixação vale para a política testada, que usou núcleos do mesmo socket por nodo e pode ter afetado a localização da memória.

Para repetir os diagnósticos no Hype, use as mesmas variáveis MPI da seção anterior e ajuste a grade antes de submeter cada job **separadamente**:

```bash
export SIZES=1024
export NODES=1,2
export PROCESSES=4,8
export REPETITIONS=5
sbatch --time=00:10:00 experiments/slurm_phases.sh
# Após concluir o primeiro job:
sbatch --time=00:10:00 experiments/slurm_affinity.sh
```

O primeiro job gera `results/phases-job-ID/` e `matmul-fases-ID.out`/`.err`; o segundo compara as políticas `baseline` e `pinned` e gera `results/affinity-job-ID/` e `matmul-afinidade-ID.out`/`.err`. Em ambos, `COMPLETE` indica que validação, coleta e resumo terminaram; confira também `sacct` e os logs. `raw.csv` registra as medições por rank, `runs.csv` as execuções e `metadata.json` os parâmetros e a topologia. No experimento de afinidade, `affinity_runs.csv` registra possíveis sobreposições de máscaras e `affinity_comparison.csv` compara as médias das políticas. Sobreposição de máscaras não comprova execução simultânea no mesmo núcleo. A instrumentação acrescenta chamadas de relógio e suas medições devem ser identificadas separadamente das do experimento principal.

## Arquivos para entrega

Além dos três fontes, `Makefile`, `README.md` e `prompts.txt`, inclua o relatório em PDF, os scripts de `experiments/` e os dados brutos dos experimentos apresentados, com metadados e logs necessários à conferência. Inclua também as figuras usadas no relatório. Os dados ignorados pelo Git devem ser copiados explicitamente ao montar o arquivo compactado; um pacote gerado somente a partir dos arquivos rastreados não os incluirá.
