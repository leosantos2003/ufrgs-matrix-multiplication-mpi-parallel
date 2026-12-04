# Diagnóstico de fases e afinidade da multiplicação MPI

Este diagnóstico investiga a piora observada no job 843126 ao aumentar de quatro para oito processos em dois nodos. Ele mede as versões MPI de referência e otimizada com a mesma distribuição e os mesmos coletivos da comparação principal. Os executáveis instrumentados são separados; os fontes originais e seus tempos anteriores não são modificados.

## Resultado do job 843149

O job 843149 foi concluído em `hype1` e `hype3`, com `N = 1024`, 4 e 8 processos e cinco repetições por configuração. Em dois nodos, na versão otimizada, o tempo médio de broadcast mais distribuição no rank de maior total local passou de **112,2 ms para 324,3 ms** ao aumentar de quatro para oito processos; o cálculo aproximado caiu de **86,5 ms para 53,8 ms**. A referência teve comportamento semelhante. Os tempos de coletivos incluem possíveis esperas e não identificam a causa exata. A tabela completa, com desvios padrão e as duas versões, está na [avaliação no Hype](AVALIACAO_HYPE.md#diagnóstico-de-fases-job-843149).

Esse job usou a versão anterior da instrumentação, que registrou os hosts dos ranks, mas não as máscaras de afinidade. Seus arquivos anteriores estão preservados em [`experiments/archive/job-843149/`](../experiments/archive/job-843149/), com extensão `.txt`; os hashes coincidem com o `metadata.json` do job. Para reproduzir a instrumentação histórica em uma **cópia separada** do projeto, copie-os de volta para os caminhos originais, inclusive `Makefile`, antes de compilar. A versão atual não reconstrói retroativamente o estado do job 843149.

## Resultado do job 843277

Em `hype2` e `hype3`, a coleta concluiu 40 medições com `N = 1024`, ambas as versões, quatro e oito processos e um ou dois nodos. As 240 amostras por rank registraram máscaras contendo as 40 CPUs lógicas de cada nodo antes e depois da região medida; a CPU observada mudou entre os dois instantes em 104 amostras. As máscaras amplas foram observadas apesar da opção solicitada `--cpu-bind=verbose,cores`; elas não demonstram uso simultâneo de um mesmo núcleo nem qual componente configurou a afinidade.

Em dois nodos, na versão otimizada, broadcast mais distribuição no rank de maior total local passaram de **112,4 ms para 313,9 ms** entre quatro e oito processos; o cálculo aproximado caiu de **85,8 ms para 50,6 ms**. Essa observação é compatível com a conclusão do job 843149, mas não demonstra se a afinidade causou a diferença. A [avaliação no Hype](AVALIACAO_HYPE.md#afinidade-e-fases-job-843277) traz mais detalhes e os dados. As versões exatas da instrumentação e do `Makefile` usadas no job estão em [`experiments/archive/job-843277/`](../experiments/archive/job-843277/), com hashes verificados contra o `metadata.json`.

## Resultado do job 843301

A comparação controlada concluiu 80 medições e suas validações em `hype2` e `hype3`, com `N = 1024`, ambas as versões, quatro e oito processos, um e dois nodos e cinco repetições por configuração. As 240 amostras de ranks em `baseline` tinham máscaras `0–39`; as 240 em `pinned` tinham uma CPU por rank e núcleos físicos distintos no mesmo nodo nas duas amostras. O marcador `COMPLETE` está presente e o arquivo principal de erros está vazio.

Nas oito configurações, a média do tempo total com a fixação foi maior que com a política do ambiente. Para a versão otimizada, as variações foram **+21,0% e +24,7%** em um nodo, com quatro e oito processos, e **+1,4% e +7,3%** em dois nodos. Em dois nodos, broadcast mais distribuição no rank de maior total local aumentaram de **109,3 para 297,9 ms** em `baseline` e de **109,9 para 294,4 ms** em `pinned`, entre quatro e oito processos. Os tempos de coletivos incluem possíveis esperas; a fixação testada não eliminou a degradação nem identifica sua causa.

A política `pinned` usou CPUs no mesmo socket e domínio NUMA de cada nodo, pode afetar a localização da memória e não controla threads auxiliares MPI. As duas amostras de afinidade não descrevem todos os instantes da execução. Esses resultados não descartam benefícios de outras políticas de afinidade ou memória. A [avaliação no Hype](AVALIACAO_HYPE.md#comparação-de-afinidade-job-843301) apresenta os tempos com desvios, as limitações e links para os dados; preserve os arquivos de `results/affinity-job-843301/` e os logs Slurm separadamente do Git. Os hashes de fontes e scripts atuais coincidem com os registrados no job.

## Aprofundamentos opcionais

Os diagnósticos já permitem relatar que, nesta configuração, o aumento de processos reduziu o tempo de cálculo aproximado, enquanto o aumento do tempo nas etapas de comunicação e espera superou essa redução. As causas precisas ainda não foram identificadas. As investigações abaixo são **opcionais** e não condicionam o uso dos resultados existentes no relatório:

1. **Transporte e algoritmos de coletivas:** consultar a documentação ou administração do PCAD sobre os transportes e configurações MPI recomendados para o Hype. Em uma coleta separada, comparar a configuração usada nos jobs com alternativas disponíveis e recomendadas, variando um fator por vez. Registrar a configuração solicitada e, quando possível, verificar a efetivamente usada. Comparar o tempo total e as fases para quatro e oito processos em dois nodos, com as mesmas entradas, validação, distribuição de ranks e repetições. A configuração `ob1` com `self,vader,tcp` utilizada nos jobs não estabelece qual alternativa seria mais rápida; `--mpi=pmix` seleciona a integração de inicialização, não o transporte dos dados.
2. **Outras alocações e políticas de afinidade/NUMA:** repetir as configurações em jobs independentes, preferencialmente em diferentes pares de nodos e horários, registrando cada alocação. Em outro contraste controlado, comparar a política padrão, a fixação já testada e, conforme os recursos disponíveis, uma distribuição de ranks entre sockets ou políticas de memória diferentes. Registrar a topologia, as máscaras efetivas e a política de memória, verificando, quando possível, a localização real das páginas. A fixação do job 843301 usou apenas uma política e não permite generalizar para todas as opções NUMA.

Em cada comparação, preserve resultados individuais, parâmetros, versões, logs e hashes; valide a saída e reporte média, desvio padrão e diferenças entre alocações. Mantenha as coletas distintas do job principal e altere somente o fator investigado em cada contraste, pois afinidade, localidade da memória, rede e algoritmos podem interagir. Embora os diagnósticos anteriores tenham usado mais de um par de nodos, eles não constituem essas comparações sistemáticas adicionais.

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

## Comparação controlada de afinidade

O script [`slurm_affinity.sh`](../experiments/slurm_affinity.sh) compara, na **mesma alocação**, duas políticas sobre os mesmos executáveis instrumentados:

- `baseline`: mantém a afinidade estabelecida pelo ambiente e registra as máscaras efetivas. Ela não é necessariamente ampla em outra alocação.
- `pinned`: após `MPI_Init` e antes da alocação das matrizes, cada rank local tem sua thread principal fixada a uma CPU lógica permitida de um núcleo físico diferente dos demais ranks no mesmo nodo. A implementação usa `MPI_Comm_split_type`, as máscaras existentes e a topologia Linux em `/sys`; escolhe núcleos distintos sem aumentar as permissões originais. Esse preparo extra ocorre antes da região cronometrada e pode também afetar a localização de memória. Threads auxiliares MPI não são controladas pela fixação da thread principal.

Ambas as políticas usam reduções adicionais após `MPI_Init` para confirmar que todos os ranks receberam a mesma política; apenas `pinned` executa a seleção e a fixação por nodo. Essas operações são anteriores à região medida e não modificam os fontes MPI da comparação principal.

O coletor confere se cada rank recebeu a política solicitada e exige, para **todas as validações e medições `pinned`**, uma única CPU permitida por rank, a mesma máscara nas duas amostras, topologia identificada e nenhuma sobreposição de núcleo físico no mesmo nodo. Se isso falhar, o job é interrompido; não se deve rotular os dados parciais como comparação completa. Mesmo passando, essas duas amostras não comprovam que a máscara permaneceu inalterada durante cada instante do cálculo.

Atualize no PCAD os três fontes, `Makefile` e a pasta `experiments/`, incluindo os arquivos novos `pin_mpi_cores.h` e `slurm_affinity.sh`. Na raiz do projeto, após carregar os módulos necessários:

```bash
export SIZES=1024
export NODES=1,2
export PROCESSES=4,8
export REPETITIONS=5
export SRUN_OPTIONS=--mpi=pmix
export OMPI_MCA_pml=ob1
export OMPI_MCA_btl=self,vader,tcp
sbatch --time=00:10:00 experiments/slurm_affinity.sh
```

São **16 configurações e 80 medições**, cinco por combinação de versão, política, nodos e processos, embaralhadas em cada repetição, além das validações completas. Dez minutos são uma estimativa. O resultado fica em `results/affinity-job-ID/`, com logs `matmul-afinidade-ID.out` e `.err`; `COMPLETE` indica fim da validação, coleta e resumo. Preserve também falhas e dados parciais para diagnóstico. Não execute outro job deste projeto simultaneamente na mesma cópia, pois ambos recompilam em `build/`.

Após o job terminar, no PCAD, substitua `ID` e confira `sacct -j ID --format=JobID,State,ExitCode,Elapsed,NodeList`, `matmul-afinidade-ID.err` e `results/affinity-job-ID/COMPLETE`. No terminal **do seu computador**, a partir da raiz do projeto, copie os resultados e os logs:

```bash
mkdir -p results/affinity-job-ID
rsync -av -e "ssh -i ~/.ssh/id_ed25519 -o IdentitiesOnly=yes" \
  lrsantos@pcad.inf.ufrgs.br:~/trabalho-3-mpi/results/affinity-job-ID/ results/affinity-job-ID/
rsync -av -e "ssh -i ~/.ssh/id_ed25519 -o IdentitiesOnly=yes" \
  lrsantos@pcad.inf.ufrgs.br:~/trabalho-3-mpi/matmul-afinidade-ID.out \
  lrsantos@pcad.inf.ufrgs.br:~/trabalho-3-mpi/matmul-afinidade-ID.err ./
```

`affinity_comparison.csv` compara as médias `baseline` e `pinned` para tempo total e fases do rank de maior tempo total local de cada execução. A coluna `baseline_over_pinned` é uma razão das médias; valores acima de 1 favorecem a fixação. Para broadcast mais distribuição, os tempos são somados no **mesmo rank** em cada execução. Confira `raw.csv` e `affinity_runs.csv`: uma comparação só testa o contraste desejado se as máscaras `baseline` e `pinned` de fato diferirem. `summary.csv` e `runs.csv` mantêm as duas políticas separadas por `affinity_policy`. Compare também os desvios padrão e as observações individuais; não suponha ganho ou causalidade antes dos resultados.

## Acompanhar a coleta de fases

Para o job submetido com `slurm_phases.sh`, anote o ID e confira:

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
