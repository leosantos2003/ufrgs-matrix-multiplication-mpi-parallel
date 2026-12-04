# Avaliação no Hype: teste realizado e próximos passos

Este documento registra os testes coletados no Hype e propõe os próximos experimentos entre [`matmul_seq.c`](../matmul_seq.c) e [`matmul_mpi.c`](../matmul_mpi.c).

## Teste realizado

O job **842740** foi executado em 4 de dezembro de 2026, usando os nodos `hype3` e `hype5`. O Slurm registrou conclusão com código `0:0` e tempo total de **54 segundos**. O ambiente registrado inclui GCC 12.2.0, Open MPI 4.1.4 e CPUs Intel Xeon E5-2650 v3.

A entrada foi uma matriz de dimensão `N = 32`. Cada configuração teve cinco medições: sequencial; MPI com um e dois processos em um nodo; e MPI com dois processos em dois nodos. O script validou, antes das medições, o resultado completo de cada configuração MPI contra o sequencial. Todas as execuções medidas tiveram checksum `2347744`.

O tempo abaixo é a região cronometrada pelos programas; não inclui inicialização dos processos, validação, análise ou geração dos gráficos. Por isso, não deve ser comparado diretamente com os 54 segundos de duração do job.

| Configuração | Tempo médio ± desvio padrão (µs) | Speedup sobre o sequencial |
|---|---:|---:|
| Sequencial | 28,37 ± 2,15 | 1,00 |
| MPI: 1 processo, 1 nodo | 41,60 ± 17,26 | 0,68 |
| MPI: 2 processos, 1 nodo | 96,32 ± 9,31 | 0,29 |
| MPI: 2 processos, 2 nodos | 495,88 ± 92,98 | 0,057 |

Speedup é a razão entre a média dos tempos sequenciais e a média dos tempos MPI para o mesmo `N`. Os números completos estão em [`summary.csv`](../results/job-842740/summary.csv); medições individuais, em [`raw.csv`](../results/job-842740/raw.csv); e dados do ambiente, em [`metadata.json`](../results/job-842740/metadata.json). O log principal está em [`matmul-842740.out`](../matmul-842740.out).

## Interpretação

O teste é bem-sucedido como **verificação funcional**: compilação, execução com um e dois nodos, validação, coleta, análise e gráficos foram concluídos. Nesse ambiente e para `N = 32`, todas as configurações MPI tiveram tempo médio maior que a sequencial. Com dois processos, o tempo médio em dois nodos foi cerca de **5,1 vezes** o tempo em um nodo.

Minha avaliação é que uma matriz tão pequena provavelmente oferece pouco cálculo para amortizar comunicação e sincronização. A maior latência entre nodos é uma hipótese coerente com os dados, mas não foi medida separadamente: o tempo MPI reúne comunicação e cálculo. O teste com `N = 512`, apresentado adiante, oferece uma comparação com uma carga maior. Para atribuir causas com mais segurança, ainda são necessárias medições por fase ou outras ferramentas de análise.

A variabilidade também merece atenção. Na configuração MPI de um processo, uma das cinco medições foi **72,36 µs**, enquanto as demais ficaram entre **32,81 e 36,50 µs**. Ela influencia a média e o desvio padrão. Não há evidência suficiente para descartá-la ou atribuir-lhe uma causa; é melhor preservar os dados e verificar se o comportamento se repete. Os intervalos bootstrap do resumo usam apenas cinco observações por grupo e reamostragem independente; dependência temporal ou condições compartilhadas podem afetar sua interpretação.

A implementação sequencial mede apenas a multiplicação e acessa `B` por colunas; a MPI inclui comunicação e usa `B` transposta. Assim, o speedup combina paralelismo, comunicação e diferenças de localidade de memória. Os detalhes estão em [Como funciona o código MPI](MATMUL_MPI.md).

Os gráficos mostram medições individuais, médias e variabilidade. Ao comparar os gráficos de [um nodo](../results/job-842740/figures/tempo_n32_nodos1.png) e [dois nodos](../results/job-842740/figures/tempo_n32_nodos2.png), observe que as **escalas verticais são diferentes**. Os dados e imagens em `results/` estão ignorados pelo Git; preserve-os e inclua-os na entrega conforme necessário.

## Aviso do Open MPI

Nos logs individuais das execuções MPI, inclusive na execução em dois nodos, o Open MPI informou que encontrou dispositivos OpenFabrics sem portas ativas detectadas ou utilizáveis e que o componente `openib` seria ignorado. Um exemplo está em [`logs/00006.txt`](../results/job-842740/logs/00006.txt). O arquivo de erros principal do job estava vazio porque o coletor salva o `stderr` de cada execução em seu próprio log.

A execução terminou corretamente, mas esse aviso **não identifica qual transporte foi usado** nem demonstra quanto ele influenciou os tempos. Antes de interpretar a escalabilidade multinodo, verifique com a documentação ou administração do PCAD qual rede e qual configuração MPI são recomendadas. Registre a configuração utilizada e não apenas suprima o aviso. O uso de `--mpi=pmix` funcionou neste teste, mas a seleção do plugin de inicialização não confirma, por si só, o transporte de dados.

## Piloto com N = 512

O job **843111** foi concluído em 31 segundos, nos nodos `hype1` e `hype2`. Foram realizadas cinco medições por configuração; antes da coleta, o resultado completo de cada configuração MPI foi comparado com o sequencial. Todas as execuções medidas tiveram checksum `9663542224`.

A primeira tentativa do piloto em dois nodos havia atingido o limite de tempo. Nos diagnósticos seguintes, o programa concluiu com TCP explícito; essa configuração foi registrada manualmente para o job 843111. O histórico e suas limitações estão em [Diagnóstico MPI no Hype](DIAGNOSTICO_MPI_HYPE.md).

| Configuração | Tempo médio ± desvio padrão (ms) | Speedup sobre o sequencial |
|---|---:|---:|
| Sequencial | 286,0 ± 3,9 | 1,00 |
| MPI: 1 processo, 1 nodo | 133,9 ± 0,5 | 2,14 |
| MPI: 2 processos, 1 nodo | 70,3 ± 0,3 | 4,07 |
| MPI: 4 processos, 1 nodo | 41,0 ± 1,6 | 6,97 |
| MPI: 2 processos, 2 nodos | 102,8 ± 0,5 | 2,78 |
| MPI: 4 processos, 2 nodos | 74,8 ± 1,4 | 3,82 |

O resumo completo e seus intervalos bootstrap estão em [`summary.csv`](../results/job-843111/summary.csv); as medições, em [`raw.csv`](../results/job-843111/raw.csv); e os gráficos, em [`figures/`](../results/job-843111/figures/). A configuração de comunicação foi anotada em [`mpi-environment.txt`](../results/job-843111/mpi-environment.txt); ela não foi capturada automaticamente pelo coletor.

Para `N = 512`, a versão MPI teve tempo médio menor que a sequencial em todas as configurações. Em um nodo, aumentar de um para dois e quatro processos reduziu o tempo MPI em aproximadamente **1,90 e 3,27 vezes**, respectivamente, tomando a própria execução MPI com um processo como referência.

O speedup de **6,97 vezes** sobre o sequencial com quatro processos não deve ser atribuído inteiramente ao paralelismo: a versão MPI com um processo já foi **2,14 vezes** mais rápida que a sequencial. Além de terem trechos cronometrados diferentes, a MPI usa `B` transposta e exclui o custo de preparação dessa matriz, enquanto o sequencial acessa `B` por colunas.

Com a mesma quantidade de processos, dois nodos apresentaram tempos médios cerca de **46% maiores** para dois processos e **82% maiores** para quatro processos em relação a um nodo. Comunicação e distribuição de dados são possíveis explicações, mas os tempos medidos não isolam esses custos. As cinco repetições de cada configuração ficaram relativamente próximas, porém uma única alocação e cinco observações não bastam para caracterizar toda a variabilidade.

O resultado de `N = 32` é útil como contraste, mas usou outros nodos e seleção padrão de comunicação; o job de `N = 512` registrou TCP explícito. Essas diferenças devem acompanhar qualquer comparação entre os dois testes.

### Como reproduzir o piloto

Para reproduzir o piloto com a configuração registrada, na raiz do projeto **no PCAD**, execute:

```bash
cd ~/trabalho-3-mpi
export SIZES=512
export PROCESSES=1,2,4
export NODES=1,2
export REPETITIONS=5
export SRUN_OPTIONS=--mpi=pmix
export OMPI_MCA_pml=ob1
export OMPI_MCA_btl=self,vader,tcp

sbatch --time=00:03:00 experiments/slurm.sh
```

O coletor testa a versão sequencial, MPI com 1, 2 e 4 processos em um nodo e MPI com 2 e 4 processos em dois nodos. Cada configuração tem cinco repetições. O limite de três minutos é uma **estimativa**, não uma garantia: há mais passos `srun` e maior carga que no job 842740. Se ocorrer `TIMEOUT`, consulte o avanço no log e ajuste o tempo para a próxima tentativa. Solicitações menores podem facilitar o encaixe na fila, mas a disponibilidade dos nodos também importa.

Acompanhe com `squeue -j ID` e, depois da conclusão, verifique `sacct`, `matmul-ID.out`, `matmul-ID.err` e `results/job-ID/`, substituindo `ID` pelo número retornado. O arquivo `COMPLETE` confirma o fim da coleta; confira também `summary.csv` e `figures/` para análise e gráficos.

## Piloto com N = 1024

O job **843113** concluiu a coleta nos nodos `hype1` e `hype2`, com cinco medições por configuração. As versões MPI foram validadas elemento a elemento antes das medições, e todas as execuções medidas tiveram checksum `77309180348`. A configuração MPI foi registrada manualmente como `pml=ob1` e `btl=self,vader,tcp`; ela não foi capturada automaticamente pelo coletor.

| Configuração | Tempo médio ± desvio padrão (s) | Speedup sobre o sequencial |
|---|---:|---:|
| Sequencial | 2,259 ± 0,041 | 1,00 |
| MPI: 1 processo, 1 nodo | 1,071 ± 0,001 | 2,11 |
| MPI: 2 processos, 1 nodo | 0,547 ± 0,004 | 4,13 |
| MPI: 4 processos, 1 nodo | 0,330 ± 0,024 | 6,84 |
| MPI: 8 processos, 1 nodo | 0,194 ± 0,008 | 11,62 |
| MPI: 2 processos, 2 nodos | 0,677 ± 0,001 | 3,34 |
| MPI: 4 processos, 2 nodos | 0,421 ± 0,001 | 5,37 |
| MPI: 8 processos, 2 nodos | 0,495 ± 0,008 | 4,56 |

Os dados completos estão no [`summary.csv`](../results/job-843113/summary.csv) e no [`raw.csv`](../results/job-843113/raw.csv); o ambiente está em [`metadata.json`](../results/job-843113/metadata.json) e a configuração de comunicação anotada manualmente em [`mpi-environment.txt`](../results/job-843113/mpi-environment.txt). Os gráficos estão em [`figures/`](../results/job-843113/figures/). Os dados brutos e os logs estão ignorados pelo Git e precisam ser preservados separadamente.

Em um nodo, a versão MPI ficou mais rápida à medida que foram adicionados processos. O speedup de **11,62 vezes** frente ao sequencial não pode ser atribuído apenas ao paralelismo: a versão MPI com um processo já foi **2,11 vezes** mais rápida que a sequencial. O MPI usa `B` transposta e exclui o custo da transposição, além de incluir comunicação na região medida; o sequencial acessa `B` por colunas e mede só a multiplicação. Tomando a própria MPI com um processo como referência, a redução do tempo em um nodo foi de aproximadamente **1,96, 3,24 e 5,51 vezes** com dois, quatro e oito processos, respectivamente.

Em dois nodos, a média aumentou de **0,421 s com quatro processos para 0,495 s com oito**, cerca de **18%**. As cinco observações com oito processos ficaram entre aproximadamente 0,483 e 0,507 s; o comportamento não decorre de uma única medição extrema. Ainda assim, trata-se de uma única alocação. Contenção, distribuição dos ranks e algoritmos coletivos são hipóteses, não causas demonstradas. Para investigá-las, é necessário repetir as configurações em outras alocações e medir as fases separadamente, sem inserir barreiras que alterem desnecessariamente o comportamento.

Na comparação com `N = 512`, a diferença entre tempos em dois e um nodo diminuiu para dois e quatro processos, mantendo-se os mesmos nodos e a configuração TCP anotada. Os dados vieram, porém, de jobs distintos, e isso não permite generalizar a tendência para todas as configurações; com oito processos em `N = 1024`, a diferença voltou a ser grande. Os intervalos bootstrap também devem ser interpretados com cautela: há apenas cinco repetições, possivelmente sujeitas a condições compartilhadas na mesma alocação.

## Coleta de referência com diferentes tamanhos

O job **843114** concluiu a coleta no Hype usando `hype1` e `hype2`, para `N = 256, 512, 1024`, 1, 2, 4 e 8 processos e todas as combinações válidas de um e dois nodos. São 24 configurações, cada uma com cinco repetições, totalizando **120 medições**. Antes delas, o coletor comparou a matriz completa de cada configuração MPI com a versão sequencial. Os checksums permaneceram consistentes em cada tamanho.

O ambiente registrado inclui GCC 12.2.0 e Open MPI 4.1.4. As opções `pml=ob1` e `btl=self,vader,tcp` constam em um [registro manual](../results/job-843114/mpi-environment.txt), pois o coletor ainda não salva automaticamente essas variáveis. Trata-se de uma única alocação nos mesmos dois nodos: a estabilidade entre suas repetições não demonstra que o desempenho será igual em outros pares ou horários.

Tempos médios ± desvios padrão **em milissegundos**:

| Configuração | N = 256 | N = 512 | N = 1024 |
|---|---:|---:|---:|
| Sequencial | 35,069 ± 0,646 | 282,154 ± 4,931 | 2219,440 ± 36,541 |
| MPI: 1 processo, 1 nodo | 16,905 ± 0,184 | 134,705 ± 1,214 | 1071,035 ± 1,671 |
| MPI: 2 processos, 1 nodo | 9,130 ± 0,170 | 69,958 ± 0,407 | 545,316 ± 1,331 |
| MPI: 4 processos, 1 nodo | 5,407 ± 0,081 | 42,516 ± 0,635 | 324,265 ± 21,189 |
| MPI: 8 processos, 1 nodo | 3,632 ± 0,171 | 24,437 ± 0,721 | 203,490 ± 9,271 |
| MPI: 2 processos, 2 nodos | 18,273 ± 0,109 | 102,683 ± 0,399 | 676,386 ± 0,933 |
| MPI: 4 processos, 2 nodos | 17,531 ± 0,186 | 74,350 ± 0,607 | 422,587 ± 4,090 |
| MPI: 8 processos, 2 nodos | 26,467 ± 0,490 | 108,543 ± 0,734 | 496,501 ± 7,982 |

O [resumo completo](../results/job-843114/summary.csv) inclui speedups sobre o sequencial e intervalos bootstrap; os [dados brutos](../results/job-843114/raw.csv), [metadados](../results/job-843114/metadata.json), [logs](../results/job-843114/logs/) e [gráficos](../results/job-843114/figures/) permitem examinar cada execução. A pasta `results/` está ignorada pelo Git e deve ser preservada separadamente.

Em um nodo, aumentar a quantidade de processos diminuiu o tempo nos três tamanhos. Para `N = 1024`, oito processos reduziram o tempo MPI cerca de **5,26 vezes** em relação à própria versão MPI com um processo. O speedup sobre a versão sequencial foi **10,91**, mas essa razão também reflete diferenças de acesso à memória e de trechos cronometrados entre os dois códigos.

Em dois nodos, oito processos foram mais lentos que quatro nos três tamanhos: cerca de **51%** em `N = 256`, **46%** em `N = 512` e **17,5%** em `N = 1024`. Para `N = 1024`, esse comportamento já havia aparecido no piloto 843113, que usou o mesmo par de nodos. Comunicação, distribuição e afinidade dos ranks e algoritmos coletivos são hipóteses a investigar; os tempos atuais não separam comunicação de cálculo e não comprovam qual fator é responsável.

### Reprodução da referência

Para repetir essa grade no PCAD, após conferir a configuração de rede recomendada e o limite de tempo da partição:

```bash
cd ~/trabalho-3-mpi
export SIZES=256,512,1024
export PROCESSES=1,2,4,8
export NODES=1,2
export REPETITIONS=5
export SRUN_OPTIONS=--mpi=pmix
export OMPI_MCA_pml=ob1
export OMPI_MCA_btl=self,vader,tcp

sbatch --time=00:03:00 experiments/slurm.sh
```

O limite é uma estimativa, não uma garantia. A reserva inclui compilação, validação, inicialização dos passos, medições e geração dos resultados. Se ocorrer `TIMEOUT`, preserve os logs e ajuste o limite. Para mais de oito processos em um nodo, ajuste também os recursos do script. Evite jobs simultâneos na mesma pasta, pois ambos recompilam os executáveis em `build/`.

## Próxima etapa: versão otimizada

1. Preserve `matmul_mpi.c` como referência gerada por IA e desenvolva a versão otimizada em um arquivo separado.
2. Investigue o custo de broadcast, distribuição, cálculo local e coleta. Em uma versão instrumentada separada, meça as fases por rank e agregue as estatísticas fora da região principal; não some máximos de fases como se fossem necessariamente o tempo total, nem insira barreiras que alterem o comportamento sem necessidade.
3. Escolha e teste otimizações guiadas pelos resultados, preservando o contrato de entrada, o resultado completo e a definição do tempo. O documento [Oportunidades de otimização](OPORTUNIDADES_OTIMIZACAO.md) reúne hipóteses e compromissos.
4. Amplie o `Makefile` e os scripts de coleta para incluir a terceira versão e validar cada matriz elemento a elemento contra a versão sequencial. Os scripts atuais comparam apenas as versões sequencial e MPI gerada por IA.
5. Execute novamente as duas versões MPI nas mesmas configurações e condições, com pelo menos cinco repetições por configuração. Compare a média de tempos e calcule o ganho como `tempo médio da versão IA / tempo médio da otimizada`. Inclua casos em que a otimizada não vencer e investigue as diferenças.

## O que comparar e registrar

- Para cada tamanho e quantidade de nodos, apresente média e desvio padrão dos tempos, observações individuais e speedup sobre o sequencial com o mesmo `N`.
- Compare um e dois nodos com o mesmo número de processos; investigue se a diferença varia com a carga. Compare também processos diferentes mantendo `N` e nodos fixos.
- Inspecione as sequências de medições e os logs, investigue valores atípicos e preserve os dados. Cinco repetições são o mínimo solicitado, mas não garantem uma boa estimativa da distribuição ou da incerteza.
- Registre nodos, alocação, versão MPI, compiladores, flags, afinidade e eventuais avisos. Não misture resultados de ambientes diferentes sem identificá-los.
- Trate custos de comunicação, balanceamento, memória e sincronização como hipóteses até medi-los ou obter evidências adicionais. Apresente cenários sem ganho também.

A futura comparação da versão MPI otimizada com a versão gerada por IA exige uma terceira implementação e adaptação do coletor. Ela deverá usar o mesmo problema, entrada, recursos, contrato de saída e definição de tempo; ainda não é possível calcular esse ganho com os dados atuais.