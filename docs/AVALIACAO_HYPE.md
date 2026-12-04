# Avaliação no Hype: teste realizado e próximos passos

Este documento registra o teste funcional já coletado no Hype e propõe os próximos experimentos entre [`matmul_seq.c`](../matmul_seq.c) e [`matmul_mpi.c`](../matmul_mpi.c). Os comandos de acesso ao PCAD e de transferência de arquivos estão no [tutorial da Hype](TUTORIAL_HYPE.md).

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

Minha avaliação é que uma matriz tão pequena provavelmente oferece pouco cálculo para amortizar comunicação e sincronização. A maior latência entre nodos é uma hipótese coerente com os dados, mas não foi medida separadamente: o tempo MPI reúne comunicação e cálculo. Serão necessários tamanhos maiores e, para atribuir causas com mais segurança, medições por fase ou outras ferramentas de análise.

A variabilidade também merece atenção. Na configuração MPI de um processo, uma das cinco medições foi **72,36 µs**, enquanto as demais ficaram entre **32,81 e 36,50 µs**. Ela influencia a média e o desvio padrão. Não há evidência suficiente para descartá-la ou atribuir-lhe uma causa; é melhor preservar os dados e verificar se o comportamento se repete. Os intervalos bootstrap do resumo usam apenas cinco observações por grupo e reamostragem independente; dependência temporal ou condições compartilhadas podem afetar sua interpretação.

A implementação sequencial mede apenas a multiplicação e acessa `B` por colunas; a MPI inclui comunicação e usa `B` transposta. Assim, o speedup combina paralelismo, comunicação e diferenças de localidade de memória. Os detalhes estão em [Como funciona o código MPI](MATMUL_MPI.md).

Os gráficos mostram medições individuais, médias e variabilidade. Ao comparar os gráficos de [um nodo](../results/job-842740/figures/tempo_n32_nodos1.png) e [dois nodos](../results/job-842740/figures/tempo_n32_nodos2.png), observe que as **escalas verticais são diferentes**. Os dados e imagens em `results/` estão ignorados pelo Git; preserve-os e inclua-os na entrega conforme necessário.

## Aviso do Open MPI

Nos logs individuais das execuções MPI, inclusive na execução em dois nodos, o Open MPI informou que encontrou dispositivos OpenFabrics sem portas ativas detectadas ou utilizáveis e que o componente `openib` seria ignorado. Um exemplo está em [`logs/00006.txt`](../results/job-842740/logs/00006.txt). O arquivo de erros principal do job estava vazio porque o coletor salva o `stderr` de cada execução em seu próprio log.

A execução terminou corretamente, mas esse aviso **não identifica qual transporte foi usado** nem demonstra quanto ele influenciou os tempos. Antes de interpretar a escalabilidade multinodo, verifique com a documentação ou administração do PCAD qual rede e qual configuração MPI são recomendadas. Registre a configuração utilizada e não apenas suprima o aviso. O uso de `--mpi=pmix` funcionou neste teste, mas a seleção do plugin de inicialização não confirma, por si só, o transporte de dados.

## Próximo teste: piloto com N = 512

O objetivo é testar uma carga maior e estimar duração, mantendo a comparação entre um e dois nodos. Na raiz do projeto **no PCAD**, execute:

```bash
cd ~/trabalho-3-mpi
export SIZES=512
export PROCESSES=1,2,4
export NODES=1,2
export REPETITIONS=5
export SRUN_OPTIONS=--mpi=pmix

sbatch --time=00:03:00 experiments/slurm.sh
```

O coletor testa a versão sequencial, MPI com 1, 2 e 4 processos em um nodo e MPI com 2 e 4 processos em dois nodos. Cada configuração tem cinco repetições. O limite de três minutos é uma **estimativa**, não uma garantia: há mais passos `srun` e maior carga que no job 842740. Se ocorrer `TIMEOUT`, consulte o avanço no log e ajuste o tempo para a próxima tentativa. Solicitações menores podem facilitar o encaixe na fila, mas a disponibilidade dos nodos também importa.

Acompanhe com `squeue -j ID` e, depois da conclusão, verifique `sacct`, `matmul-ID.out`, `matmul-ID.err` e `results/job-ID/`, substituindo `ID` pelo número retornado. O arquivo `COMPLETE` confirma o fim da coleta; confira também `summary.csv` e `figures/` para análise e gráficos. O [tutorial](TUTORIAL_HYPE.md) detalha esses passos e a cópia para o computador.

## Coleta com diferentes tamanhos

Depois de verificar o piloto e a configuração de rede, a avaliação deve abranger pelo menos os tamanhos 256, 512 e 1024, com 1, 2, 4 e 8 processos e configurações em um e dois nodos. Um único job pode solicitar os dois nodos e, dentro da mesma alocação, executar tanto configurações de um nodo quanto de dois. O script ignora pares impossíveis em que há menos processos que nodos.

Na raiz do projeto no PCAD, configure:

```bash
export SIZES=256,512,1024
export PROCESSES=1,2,4,8
export NODES=1,2
export REPETITIONS=5
export SRUN_OPTIONS=--mpi=pmix
```

Estime o limite de tempo usando a duração do piloto, considerando que o número de configurações cresce e que a multiplicação custa aproximadamente `N³`: o tempo observado para 512 **não determina** o tempo de 1024. Se necessário, execute antes um piloto isolado com `SIZES=1024`. A reserva deve incluir compilação, validação, inicialização dos passos `srun`, cinco repetições e geração dos resultados. Confira em `experiments/slurm.sh` a partição, as CPUs por nodo e o limite antes de submeter. Por exemplo, depois de escolher um limite adequado:

```bash
sbatch --time=00:10:00 experiments/slurm.sh
```

Os dez minutos acima são apenas um exemplo de formato, não uma previsão de duração. Escolha o limite com base nos pilotos e nas regras do PCAD. Para testar mais de oito processos em um nodo, ajuste também os recursos do script de submissão. Evite jobs simultâneos do projeto na mesma pasta, pois ambos recompilam os executáveis em `build/`.

## O que comparar e registrar

- Para cada tamanho e quantidade de nodos, apresente média e desvio padrão dos tempos, observações individuais e speedup sobre o sequencial com o mesmo `N`.
- Compare um e dois nodos com o mesmo número de processos; investigue se a diferença varia com a carga. Compare também processos diferentes mantendo `N` e nodos fixos.
- Inspecione as sequências de medições e os logs, investigue valores atípicos e preserve os dados. Cinco repetições são o mínimo solicitado, mas não garantem uma boa estimativa da distribuição ou da incerteza.
- Registre nodos, alocação, versão MPI, compiladores, flags, afinidade e eventuais avisos. Não misture resultados de ambientes diferentes sem identificá-los.
- Trate custos de comunicação, balanceamento, memória e sincronização como hipóteses até medi-los ou obter evidências adicionais. Apresente cenários sem ganho também.

A futura comparação da versão MPI otimizada com a versão gerada por IA exige uma terceira implementação e adaptação do coletor. Ela deverá usar o mesmo problema, entrada, recursos, contrato de saída e definição de tempo; ainda não é possível calcular esse ganho com os dados atuais.