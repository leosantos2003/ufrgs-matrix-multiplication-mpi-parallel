# Diagnóstico de fases e afinidade da multiplicação MPI

Este diagnóstico investiga a piora observada no job 843126 ao aumentar de quatro para oito processos em dois nodos. Ele mede as versões MPI de referência e otimizada com a mesma distribuição e os mesmos coletivos da comparação principal. Os executáveis instrumentados são separados; os fontes originais e seus tempos anteriores não são modificados.

## Resultado do job 843149

O job 843149 foi concluído em `hype1` e `hype3`, com `N = 1024`, 4 e 8 processos e cinco repetições por configuração. Em dois nodos, na versão otimizada, o tempo médio de broadcast mais distribuição no rank de maior total local passou de **112,2 ms para 324,3 ms** ao aumentar de quatro para oito processos; o cálculo aproximado caiu de **86,5 ms para 53,8 ms**. A referência teve comportamento semelhante. Os tempos de coletivos incluem possíveis esperas e não identificam a causa exata. A tabela completa, com desvios padrão e as duas versões, está na [avaliação no Hype](AVALIACAO_HYPE.md#diagnóstico-de-fases-job-843149).

Esse job usou a versão anterior da instrumentação, que registrou os hosts dos ranks, mas não as máscaras de afinidade. Seus dois arquivos anteriores estão preservados em [`experiments/archive/job-843149/`](../experiments/archive/job-843149/), com extensão `.txt`; os hashes coincidem com o `metadata.json` do job. Para reproduzir a instrumentação histórica em uma **cópia separada** do projeto, copie-os de volta para `experiments/matmul_mpi_phases.c` e `experiments/run_phases.py` antes de compilar. A versão atual descrita a seguir pode obter novos dados de afinidade em uma nova execução; ela não reconstrói retroativamente o estado do job 843149.

## O que é medido

[`matmul_mpi_phases.c`](../experiments/matmul_mpi_phases.c) inclui um dos fontes originais e envolve suas chamadas MPI, sem acrescentar barreiras entre as fases:

- `broadcast`: duração local de `MPI_Bcast`.
- `scatter`: duração local de `MPI_Scatterv`.
- `compute`: intervalo local desde o retorno de `MPI_Scatterv` até a entrada em `MPI_Gatherv`. Abrange `multiply_rows` e um pequeno overhead de instrumentação e de chamadas; é uma aproximação do cálculo, não um contador de CPU.
- `gather`: duração local de `MPI_Gatherv`.
- `total`: o tempo local da região original, do instante posterior à barreira inicial até o retorno de `MPI_Gatherv`.

Após `MPI_Init` e antes da barreira inicial original, cada rank registra a máscara de CPUs permitidas à sua thread principal e a CPU onde ela estava executando. A mesma captura ocorre depois da região medida e do checksum. O diagnóstico então reúne tempos, hosts e afinidade dos ranks. Não há novas barreiras entre fases, e nenhuma consulta ou coleta adicional de afinidade fica na região cronometrada. As chamadas extras a `MPI_Wtime` e o código de instrumentação, porém, podem alterar tempos e código gerado. Por isso, use o job 843126 para a comparação principal de desempenho e o diagnóstico para investigar as fases; não misture seus tempos como se fossem a mesma amostra.

As máscaras são obtidas por `sched_getaffinity` e as CPUs observadas por `sched_getcpu`, no Linux. A CPU observada é uma amostra de cada instante, e as duas máscaras não garantem que a afinidade ficou inalterada durante todo o cálculo. A instrumentação usa `CPU_SETSIZE`; se a máscara do sistema não couber, a consulta falha e o job é interrompido com erro. Os dados são reunidos após a região medida; não reconstituem o estado de execuções anteriores.

O tempo dentro de um coletivo pode incluir espera por outros ranks. Não é uma medida isolada de transferência de rede. Diferenças entre tempos por rank também podem refletir chegada em momentos diferentes, agendamento ou afinidade. O maior tempo de cada fase pode pertencer a um rank diferente; **não some os máximos de fases** para inferir o tempo total. O rank crítico é o de maior tempo total local naquela execução; mesmo suas fases não somam exatamente o total, pois há pequenos trechos e overhead entre as medições. Não são comparados timestamps absolutos entre nodos.

## Compilar e submeter no Hype

Atualize no PCAD `Makefile`, `matmul_seq.c`, `matmul_mpi.c`, `matmul_mpi_optimized.c` e a pasta `experiments/`. Os novos arquivos `experiments/matmul_mpi_phases.c`, `experiments/run_phases.py` e `experiments/slurm_phases.sh` precisam ser copiados mesmo que ainda não estejam no Git. O job compila os executáveis instrumentados no nodo de computação. Não execute simultaneamente outro job do projeto na mesma pasta, pois ambos compilam em `build/`.

Na raiz do projeto no PCAD, depois de carregar os módulos necessários, execute:

```bash
export SIZES=1024
export NODES=1,2
export PROCESSES=4,8
export REPETITIONS=5
export SRUN_OPTIONS=--mpi=pmix
export OMPI_MCA_pml=ob1
export OMPI_MCA_btl=self,vader,tcp
sbatch --time=00:10:00 experiments/slurm_phases.sh
```

A configuração padrão mede as duas versões, 4 e 8 processos, em 1 e 2 nodos: **8 configurações e 40 medições**, embaralhadas em cada repetição. Antes das medições, o coletor executa o sequencial e valida elemento a elemento a matriz completa de cada versão e configuração, além de verificar o checksum de cada execução medida. No Slurm, ele também exige que a quantidade de nomes de nodos distintos informados pelos ranks corresponda à solicitada; caso contrário, interrompe a coleta para evitar configurações incorretamente identificadas. Dez minutos são uma estimativa, não uma garantia. O transporte TCP é o utilizado no job 843126, sem implicar que seja a rede mais rápida. Se o job atingir `TIMEOUT`, preserve a coleta parcial e submeta outro com mais tempo.

Anote o ID do job e confira:

```bash
squeue -j ID
sacct -j ID --format=JobID,State,ExitCode,Elapsed,NodeList
cat matmul-fases-ID.err
tail -n 30 matmul-fases-ID.out
ls results/phases-job-ID/
```

`COMPLETE` só é criado depois da validação, coleta e resumo. Sem ele, não considere a coleta completa. Se uma execução for interrompida antes de terminar, sua saída capturada pode não aparecer no log individual. Os arquivos de diagnóstico usam um diretório e logs distintos dos do job 843126, e `results/` e `matmul-fases-*.out`/`.err` são ignorados pelo Git: copie-os para o computador e preserve-os junto aos fontes e scripts exatos.

Para copiar a coleta no terminal **do seu computador**, substitua `ID`:

```bash
rsync -av -e "ssh -i ~/.ssh/id_ed25519 -o IdentitiesOnly=yes" \
  lrsantos@pcad.inf.ufrgs.br:~/trabalho-3-mpi/results/phases-job-ID/ results/phases-job-ID/
rsync -av -e "ssh -i ~/.ssh/id_ed25519 -o IdentitiesOnly=yes" \
  lrsantos@pcad.inf.ufrgs.br:~/trabalho-3-mpi/matmul-fases-ID.out \
  lrsantos@pcad.inf.ufrgs.br:~/trabalho-3-mpi/matmul-fases-ID.err ./
```

## Arquivos e interpretação

- `raw.csv`: uma linha por rank, versão, configuração e repetição, com host, CPU observada e lista de CPUs permitidas antes (`cpu_before`, `cpus_before`) e depois (`cpu_after`, `cpus_after`), tempos das quatro fases, total local, checksum e log. A lista de CPUs é uma lista de IDs lógicos separados por vírgulas.
- `runs.csv`: uma linha por execução. Para cada fase, registra média e máximo entre ranks, rank do máximo e tempo no rank crítico; registra também o rank e o tempo total crítico.
- `affinity_runs.csv`: uma linha por execução. `changed_ranks` lista ranks cujas máscaras antes e depois diferem. Os campos `logical_overlap_before/after` listam pares de ranks no mesmo nodo cujas máscaras incluem uma mesma CPU lógica; `physical_overlap_before/after` listam pares cujas máscaras incluem threads de um mesmo core físico, identificado como `socket:core`. `topology_incomplete_hosts` identifica nodos para os quais não foi possível mapear todas as CPUs permitidas; nesse caso, a lista de sobreposições físicas é **incompleta** e um campo vazio não comprova ausência de sobreposição.
- `summary.csv`: para cada versão e configuração, média e desvio padrão entre repetições do tempo total e das estatísticas de cada fase. Por exemplo, `gather_max_seconds` resume os máximos de `gather` em cada execução; `gather_critical_seconds` resume o tempo de `gather` no rank de maior total de cada execução.
- `metadata.json`: parâmetros, nodos alocados, ambiente MPI, versões, topologia de CPUs por nodo obtida por `lscpu -p=CPU,CORE,SOCKET,NODE`, comandos de compilação planejados e hashes de fontes, scripts e executáveis. `logs/` contém as saídas e comandos de cada execução.

Compare primeiro `N = 1024`, dois nodos e 4 versus 8 processos, para ambas as versões; os casos em um nodo ajudam a contextualizar o comportamento. Examine `raw.csv`, os hosts e `affinity_runs.csv` em busca de diferenças entre ranks, máscaras alteradas e possíveis sobreposições. Sobreposição de máscaras indica que ranks **podem** usar o mesmo recurso, não que executaram nele simultaneamente. Ausência de sobreposição nas duas amostras também não demonstra o estado durante todo o cálculo. Os nomes de nodos e as máscaras não comprovam o transporte de cada mensagem. O diagnóstico por fase ajuda a localizar onde há tempo e espera; para atribuir a causa exata, podem ser necessários testes adicionais de afinidade, rede ou algoritmos de coletivas.
