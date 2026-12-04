# Avaliação no Hype: resultados e reprodução

Este documento apresenta o job **843126**, que comparou [`matmul_seq.c`](../matmul_seq.c), [`matmul_mpi.c`](../matmul_mpi.c) e [`matmul_mpi_optimized.c`](../matmul_mpi_optimized.c), além dos testes anteriores e das instruções para repetir a coleta. Os jobs históricos não incluem a versão otimizada.

## Comparação das três versões: job 843126

A coleta foi executada em `hype3` e `hype5`, com GCC 12.2.0, Open MPI 4.1.4, `pml=ob1` e `btl=self,vader,tcp`. Foram testados `N = 256, 512, 1024`, de um a oito processos e um ou dois nodos nas combinações indicadas abaixo. São **45 configurações e 225 medições**, com cinco repetições cada, além de 45 execuções de validação. Antes das medições, o coletor comparou a matriz completa de cada configuração MPI com a sequencial, usando tolerâncias relativa de `1e-12` e absoluta de `1e-9`; durante a coleta, verificou o checksum em cada execução. Isso verifica as entradas determinísticas utilizadas, não todos os valores possíveis de ponto flutuante.

A existência de `COMPLETE` e `FINISHED` e o log principal confirmam que coleta, análise e gráficos foram concluídos. O arquivo principal de erros está vazio. Os hashes dos fontes e scripts no [`metadata.json`](../results/job-843126/metadata.json) coincidem com os arquivos locais conferidos após a coleta. O comando solicitou afinidade `verbose,cores` e distribuição em blocos, porém o `stderr` dos 270 logs individuais está vazio: **as máscaras e a posição efetiva dos ranks não foram registradas nesses logs**. A alocação registrada foi de dois nodos; não é possível inferir a afinidade efetiva apenas da solicitação.

As tabelas apresentam **média ± desvio padrão em milissegundos**. O ganho é `tempo médio MPI referência / tempo médio MPI otimizada`; acima de 1 favorece a otimizada. Não se trata de speedup sobre o sequencial.

### N = 256

| Nodos | Processos | MPI referência | MPI otimizada | Ganho |
|---:|---:|---:|---:|---:|
| 1 | 1 | 16,987 ± 0,356 | 7,289 ± 1,376 | 2,331× |
| 1 | 2 | 9,074 ± 0,167 | 4,709 ± 0,653 | 1,927× |
| 1 | 4 | 5,590 ± 0,362 | 2,796 ± 0,233 | 2,000× |
| 1 | 8 | 3,684 ± 0,127 | 2,332 ± 0,265 | 1,579× |
| 2 | 2 | 18,201 ± 0,160 | 13,271 ± 0,593 | 1,371× |
| 2 | 4 | 18,072 ± 0,636 | 15,761 ± 0,257 | 1,147× |
| 2 | 8 | 25,815 ± 0,131 | 24,901 ± 0,555 | 1,037× |

### N = 512

| Nodos | Processos | MPI referência | MPI otimizada | Ganho |
|---:|---:|---:|---:|---:|
| 1 | 1 | 134,803 ± 1,185 | 56,559 ± 8,018 | 2,383× |
| 1 | 2 | 69,745 ± 0,383 | 33,884 ± 3,802 | 2,058× |
| 1 | 4 | 41,062 ± 1,677 | 18,070 ± 0,801 | 2,272× |
| 1 | 8 | 24,548 ± 0,651 | 13,138 ± 2,193 | 1,869× |
| 2 | 2 | 104,372 ± 1,471 | 60,102 ± 0,901 | 1,737× |
| 2 | 4 | 75,837 ± 1,258 | 55,125 ± 0,589 | 1,376× |
| 2 | 8 | 108,700 ± 1,026 | 96,915 ± 1,512 | 1,122× |

### N = 1024

| Nodos | Processos | MPI referência | MPI otimizada | Ganho |
|---:|---:|---:|---:|---:|
| 1 | 1 | 1074,481 ± 0,813 | 355,629 ± 10,243 | 3,021× |
| 1 | 2 | 546,156 ± 2,520 | 186,637 ± 5,810 | 2,926× |
| 1 | 4 | 311,972 ± 22,093 | 167,940 ± 30,591 | 1,858× |
| 1 | 8 | 190,751 ± 5,166 | 121,139 ± 27,524 | 1,575× |
| 2 | 2 | 677,190 ± 1,552 | 313,009 ± 4,557 | 2,163× |
| 2 | 4 | 421,872 ± 4,993 | 238,857 ± 5,561 | 1,766× |
| 2 | 8 | 500,409 ± 8,461 | 401,430 ± 6,501 | 1,247× |

A versão otimizada foi mais rápida em média nas **21 configurações**, com ganho de **1,037× a 3,021×**. O maior ganho foi em `N = 1024`, um nodo e um processo: 1074,481 ms para 355,629 ms. O menor ocorreu em `N = 256`, dois nodos e oito processos: 25,815 ms para 24,901 ms, uma redução de aproximadamente **3,5%**. Não houve configuração cuja média da otimizada fosse maior neste job; isso não garante ganho em outros ambientes ou execuções.

Em dois nodos, a versão otimizada ficou mais lenta com oito processos do que com quatro em todos os tamanhos: aproximadamente **58%**, **76%** e **68%** para `N = 256`, `512` e `1024`, respectivamente. Para `N = 1024`, passou de 238,857 ms a 401,430 ms. A referência também teve essa piora nos três tamanhos. Custos de comunicação, sincronização, afinidade e distribuição dos processos são hipóteses plausíveis, mas os tempos totais não identificam a causa. Em um nodo, para `N = 1024`, a otimizada caiu de 355,629 ms com um processo para 121,139 ms com oito: cerca de **2,94×** em relação a sua própria execução com um processo.

A variabilidade merece atenção: em `N = 1024`, um nodo e oito processos, as cinco medições otimizadas ficaram entre aproximadamente **97,4 ms e 168,8 ms**, com média 121,139 ms e desvio padrão 27,524 ms. Nenhuma medição foi descartada. Os intervalos bootstrap em `comparison.csv` usam reamostragem independente e apenas cinco observações por grupo; uma única alocação não caracteriza a variação entre nodos ou horários.

No mesmo job, as médias sequenciais foram **35,191 ms**, **288,798 ms** e **2240,388 ms**, para `N = 256`, `512` e `1024`. O speedup sobre o sequencial consta em [`summary.csv`](../results/job-843126/summary.csv), mas combina paralelismo, custos de comunicação e diferenças de acesso à memória e de região cronometrada. A comparação direta das duas versões MPI preserva a mesma entrada, saída e região medida.

Os dados estão em [`raw.csv`](../results/job-843126/raw.csv), [`summary.csv`](../results/job-843126/summary.csv), [`comparison.csv`](../results/job-843126/comparison.csv), [`metadata.json`](../results/job-843126/metadata.json), [`logs/`](../results/job-843126/logs/) e [`figures/`](../results/job-843126/figures/). O log principal é [`matmul-843126.out`](../matmul-843126.out). Os arquivos em `results/` e os logs Slurm são ignorados pelo Git e devem ser preservados com a entrega.

## Diagnóstico de fases: job 843149

O job **843149** complementou a comparação principal com executáveis instrumentados, nos nodos `hype1` e `hype3`, para `N = 1024`, 4 e 8 processos e 1 e 2 nodos. As duas versões MPI foram validadas elemento a elemento antes da coleta. Foram cinco medições por configuração; `COMPLETE` e o log principal indicam conclusão da validação, coleta e resumo. A configuração registrada foi `pml=ob1` e `btl=self,vader,tcp`.

Para cada execução, a tabela usa os tempos do **rank com maior tempo total local**, escolhido separadamente em cada repetição. Os valores são médias ± desvios padrão em milissegundos, em dois nodos. Broadcast e distribuição são somados **no mesmo rank e na mesma execução**, antes de calcular média e desvio; não são somados máximos de ranks diferentes.

| Versão | Processos | Broadcast + distribuição | Cálculo aproximado | Coleta | Total |
|---|---:|---:|---:|---:|---:|
| Referência | 4 | 112,939 ± 0,814 | 268,843 ± 2,757 | 38,582 ± 0,507 | 420,365 ± 3,388 |
| Referência | 8 | 300,174 ± 17,754 | 144,609 ± 9,216 | 55,625 ± 20,472 | 500,409 ± 3,224 |
| Otimizada | 4 | 112,238 ± 0,896 | 86,487 ± 1,578 | 38,690 ± 0,393 | 237,416 ± 1,414 |
| Otimizada | 8 | 324,299 ± 17,250 | 53,792 ± 4,243 | 29,792 ± 17,947 | 407,883 ± 4,168 |

Na otimizada, de quatro para oito processos, o cálculo aproximado caiu **32,7 ms**, enquanto broadcast mais distribuição aumentaram **212,1 ms**; o total aumentou **170,5 ms**. A referência também apresentou queda do cálculo e aumento dessas duas fases. Nos dois casos havia 2 ranks por nodo com quatro processos e 4 por nodo com oito. A diferença fornece evidência de que comunicação e espera nos coletivos contribuíram para a piora, mas não identifica isoladamente rede, algoritmo MPI, afinidade ou outro fator como causa. Tempos em coletivos podem incluir espera pela chegada dos outros ranks, e os tempos de fases de ranks distintos podem se sobrepor.

Por exemplo, na otimizada com oito processos, o tempo médio do rank 1 no broadcast foi cerca de **12,4 ms** e no `Scatterv` **255,6 ms**; no rank 7, respectivamente, **296,0 ms** e **34,5 ms**. Isso ilustra chegadas e retornos distintos entre ranks, não prova de que uma chamada específica gastou todo esse tempo transferindo dados. A afinidade efetiva não foi registrada no job 843149.

Os resultados individuais estão em [`raw.csv`](../results/phases-job-843149/raw.csv), os tempos agregados por execução em [`runs.csv`](../results/phases-job-843149/runs.csv), o resumo em [`summary.csv`](../results/phases-job-843149/summary.csv) e a configuração em [`metadata.json`](../results/phases-job-843149/metadata.json). A instrumentação introduz chamadas de relógio e foi executada em outra alocação; use o job **843126** para os ganhos principais. O [diagnóstico por fase e afinidade](DIAGNOSTICO_FASES_MPI.md) explica como executar uma nova coleta que também registra as máscaras efetivas.

## Afinidade e fases: job 843277

O job **843277** repetiu o diagnóstico de `N = 1024` em `hype2` e `hype3`, com 4 e 8 processos e um ou dois nodos, acrescentando amostras de afinidade. A validação, as 40 medições e o resumo foram concluídos. O padrão do diagnóstico anterior reapareceu: na versão otimizada em dois nodos, o broadcast mais a distribuição no rank de maior tempo total local passaram de **112,4 ms com quatro processos para 313,9 ms com oito**; o cálculo aproximado caiu de **85,8 ms para 50,6 ms**, enquanto o total passou de **238,8 ms para 407,7 ms**. São médias de cinco repetições com executáveis instrumentados, não as medições principais de ganho.

As **240 amostras por rank** registraram máscara de afinidade contendo todas as CPUs lógicas `0–39` do nodo, tanto antes da barreira inicial quanto após a região medida, embora `--cpu-bind=verbose,cores` tenha sido solicitado. Em **104 das 240 amostras**, a CPU observada depois era diferente da observada antes. Isso não determina quando uma eventual mudança ocorreu, nem prova disputa simultânea de núcleos. Também não identifica qual componente estabeleceu as máscaras. Com quatro processos havia 2 ranks por nodo; com oito, 4 por nodo. As máscaras e CPUs estão em [`raw.csv`](../results/phases-job-843277/raw.csv) e as possíveis sobreposições em [`affinity_runs.csv`](../results/phases-job-843277/affinity_runs.csv); configuração e topologia estão em [`metadata.json`](../results/phases-job-843277/metadata.json).

A afinidade ampla é uma hipótese adicional, não uma causa demonstrada da piora. O experimento do job 843301, descrito a seguir, comparou a política observada com uma fixação explícita a núcleos distintos. Não some máximos de fases de ranks diferentes nem atribua a um transporte ou componente específico uma causa que não foi medida.

## Comparação de afinidade: job 843301

O job **843301** comparou as políticas `baseline` e `pinned` na mesma alocação, nos nodos `hype2` e `hype3`, com `N = 1024`, ambas as versões MPI, quatro e oito processos, um ou dois nodos e cinco repetições por configuração. A ordem das 16 configurações foi embaralhada em cada repetição. O Slurm registrou conclusão `COMPLETED`, código `0:0`, e o arquivo principal de erros está vazio. O marcador `COMPLETE` registra a conclusão da validação, das **80 medições** e do resumo. Os hashes dos fontes e scripts registrados em `metadata.json` coincidem com os arquivos locais conferidos após a coleta.

Em `baseline`, as 240 amostras por rank tinham todas as CPUs lógicas `0–39` permitidas antes e depois da região medida. Em `pinned`, as 240 amostras tinham uma única CPU permitida, com núcleos físicos distintos para os ranks do mesmo nodo e máscaras iguais nos dois instantes. Isso valida o contraste observado nesses instantes, mas não prova que as máscaras permaneceram inalteradas em todo o intervalo. Na política padrão, a sobreposição das máscaras indica possibilidade de compartilhamento de núcleos, não execução simultânea no mesmo núcleo.

Os tempos totais abaixo são **média ± desvio padrão em milissegundos**; a variação é `100 × (média pinned / média baseline − 1)`. Cada média usa cinco execuções instrumentadas.

| Versão | Nodos | Processos | Baseline | Pinned | Variação do tempo |
|---|---:|---:|---:|---:|---:|
| Referência | 1 | 4 | 302,701 ± 23,108 | 357,566 ± 5,481 | +18,1% |
| Referência | 1 | 8 | 194,427 ± 6,564 | 201,395 ± 4,120 | +3,6% |
| Referência | 2 | 4 | 416,735 ± 2,630 | 421,284 ± 1,689 | +1,1% |
| Referência | 2 | 8 | 495,982 ± 6,338 | 519,913 ± 3,238 | +4,8% |
| Otimizada | 1 | 4 | 150,791 ± 42,080 | 182,441 ± 2,515 | +21,0% |
| Otimizada | 1 | 8 | 132,678 ± 24,675 | 165,498 ± 1,209 | +24,7% |
| Otimizada | 2 | 4 | 234,509 ± 0,948 | 237,891 ± 2,223 | +1,4% |
| Otimizada | 2 | 8 | 403,811 ± 9,952 | 433,171 ± 9,716 | +7,3% |

A política `pinned` aumentou o tempo médio em todas as oito configurações desta coleta. Nos casos otimizados em um nodo, os desvios padrão foram menores com fixação, mas as médias de `baseline` foram influenciadas por tempos individuais bastante variáveis: **104,3–187,9 ms** com quatro processos e **106,8–158,7 ms** com oito. As cinco repetições de cada configuração ocorreram numa única alocação; os resultados não garantem o mesmo comportamento em outras alocações.

Em dois nodos, na versão otimizada e no rank de maior tempo total local de cada execução, a soma de broadcast e distribuição em `baseline` passou de **109,307 ± 1,032 ms** com quatro processos para **297,937 ± 10,570 ms** com oito; o cálculo aproximado caiu de **86,373 ± 0,905 ms** para **47,574 ± 2,687 ms**. Com `pinned`, os valores de broadcast mais distribuição foram **109,943 ± 1,297 ms** e **294,432 ± 6,052 ms**, respectivamente. A fixação testada não eliminou a degradação ao aumentar o número de processos. As chamadas coletivas podem incluir espera, de modo que os valores não isolam transferência de rede nem estabelecem a causa exata.

A fixação escolheu CPUs `0–7`, todas no mesmo socket e domínio NUMA de cada nodo nesta alocação. Ela também pode afetar a localização da memória e não controla threads auxiliares do MPI. Assim, a conclusão vale para **esta política de fixação**, não para todas as distribuições de processos ou políticas de memória. Recomenda-se manter a configuração do experimento principal e apresentar o teste como investigação complementar, sem incorporar essa fixação ao código final com base nesses resultados.

Os dados estão em [`affinity_comparison.csv`](../results/affinity-job-843301/affinity_comparison.csv), [`runs.csv`](../results/affinity-job-843301/runs.csv), [`raw.csv`](../results/affinity-job-843301/raw.csv), [`affinity_runs.csv`](../results/affinity-job-843301/affinity_runs.csv) e [`metadata.json`](../results/affinity-job-843301/metadata.json); comandos e saídas individuais estão em [`logs/`](../results/affinity-job-843301/logs/). Os dados e os logs Slurm são ignorados pelo Git e devem ser preservados separadamente. O [guia de diagnóstico](DIAGNOSTICO_FASES_MPI.md#comparação-controlada-de-afinidade) descreve a instrumentação e a reprodução e apresenta [aprofundamentos opcionais](DIAGNOSTICO_FASES_MPI.md#aprofundamentos-opcionais) sobre transporte, coletivas, outras alocações e NUMA. A comparação principal entre versões continua sendo a do job **843126**.

## Como repetir o experimento

Atualize a cópia do projeto no PCAD com os três fontes, `Makefile`, `experiments/` e documentação. Antes de submeter, confira que a cópia inclui também os arquivos novos, que podem não estar sob controle de versão. Os resultados anteriores não devem ser sobrescritos. Carregue, se necessário, módulos que forneçam GCC, Open MPI, Python 3.9+ e R com suporte a PNG e SVG. Execute na raiz do projeto:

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

O script solicita dois nodos exclusivos, até oito tarefas por nodo e uma CPU por tarefa; compila as três versões dentro da alocação. Para cada tamanho, executa o sequencial em um nodo, e ambas as versões MPI com 1, 2, 4 e 8 processos em um nodo e 2, 4 e 8 em dois nodos. São 45 configurações, com cinco repetições cada: **225 medições**, além de 45 execuções de validação. O coletor compara todas as matrizes MPI com a sequencial, elemento a elemento (`rel_tol=1e-12`, `abs_tol=1e-9`), antes de medir; depois, verifica o checksum de cada execução medida. A ordem das configurações é embaralhada em cada repetição com semente registrada. A execução em um nodo usa o primeiro host da alocação; os comandos solicitam afinidade a cores e distribuição em blocos. O comando solicita também a impressão das máscaras de afinidade. No job 843126, porém, os logs individuais não as registraram; confira a afinidade e a posição efetivas por um diagnóstico apropriado antes de tirar conclusões sobre elas.

O limite de dez minutos é uma estimativa; inclui compilação, validação, medições, análise e gráficos, mas depende da alocação e da máquina. Se o job atingir `TIMEOUT`, preserve a coleta parcial e submeta um novo job com limite maior. As variáveis MPI reproduzem a configuração TCP dos jobs 843111–843114; ela permitiu a coleta, mas não demonstra ser a rede mais rápida nem resolve a causa original da falha multinodo. Verifique a recomendação do PCAD. Não execute jobs simultâneos na mesma cópia: todos recompilam os mesmos executáveis.

Anote o ID devolvido pelo `sbatch` e substitua `ID` nos comandos:

```bash
squeue -j ID
sacct -j ID --format=JobID,State,ExitCode,Elapsed,NodeList
cat matmul-ID.err
cat matmul-ID.out
ls results/job-ID
```

`COMPLETE` marca o fim da coleta, enquanto `FINISHED` marca também a conclusão da análise e dos gráficos. Verifique o estado do Slurm, ambos os marcadores e os logs: cada execução tem saída e erros em `logs/`. Falhas durante uma execução interrompem a coleta; se o processo for interrompido antes de concluir, sua saída capturada pode não ter sido gravada. `raw.csv` contém os dados individuais; `summary.csv`, média, desvio padrão e speedup sobre o sequencial; `comparison.csv`, médias das versões MPI e ganho `média da referência / média da otimizada`, com intervalo bootstrap; `figures/`, gráficos de tempos, speedups, ganhos e sequências; `metadata.json`, configurações, variáveis MPI, comandos de compilação planejados e hashes. O bootstrap reamostra independentemente os grupos e cinco observações não caracterizam todas as fontes de variação.

O tempo MPI é o máximo entre ranks da região com broadcast, distribuição, cálculo e coleta; o sequencial mede apenas a multiplicação e usa acesso a `B` diferente. Assim, o speedup sobre o sequencial não mede apenas o paralelismo. A comparação entre as duas versões MPI mantém entrada, saída e região medida equivalentes; razão de ganho acima de 1 favorece a otimizada, abaixo de 1 favorece a referência. Examine todas as configurações, inclusive as sem ganho. Os tempos totais não isolam comunicação e cálculo; use medições por fase ou ferramentas apropriadas antes de atribuir causas. Uma única alocação não estabelece a variabilidade entre nodos ou horários.

`results/`, `matmul-*.out` e `matmul-*.err` são ignorados pelo Git. Preserve-os junto com os fontes e scripts exatos identificados pelos hashes. Para a entrega, ainda serão necessários `prompts.txt` com a ferramenta e os prompts reais, dados brutos e relatório PDF; não invente esse histórico. A descrição da otimização e testes locais está em [Otimização do núcleo local](OTIMIZACAO_NUCLEO_LOCAL.md).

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

### Reprodução do piloto

A configuração histórica está descrita acima. Para repetir a grade com o coletor atual, siga o roteiro do experimento final e ajuste `SIZES=512` e `PROCESSES=1,2,4`. O coletor atual também mede a versão otimizada, portanto a execução não é idêntica ao job histórico.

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

O ambiente registrado inclui GCC 12.2.0 e Open MPI 4.1.4. As opções `pml=ob1` e `btl=self,vader,tcp` constam em um [registro manual](../results/job-843114/mpi-environment.txt), pois o coletor usado naquele job não salvava automaticamente essas variáveis. O coletor atual as registra no `metadata.json`. Trata-se de uma única alocação nos mesmos dois nodos: a estabilidade entre suas repetições não demonstra que o desempenho será igual em outros pares ou horários.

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

### Reprodução da grade

A grade de tamanhos, processos e nodos deste job é a mesma do experimento final descrito no início. A coleta atual inclui a versão otimizada e novos produtos de análise; compare as versões na mesma nova alocação, em vez de combinar diretamente medições de jobs distintos.

## O que comparar e registrar

- Para cada tamanho e quantidade de nodos, apresente média e desvio padrão dos tempos, observações individuais e speedup sobre o sequencial com o mesmo `N`.
- Compare um e dois nodos com o mesmo número de processos; investigue se a diferença varia com a carga. Compare também processos diferentes mantendo `N` e nodos fixos.
- Inspecione as sequências de medições e os logs, investigue valores atípicos e preserve os dados. Cinco repetições são o mínimo solicitado, mas não garantem uma boa estimativa da distribuição ou da incerteza.
- Registre nodos, alocação, versão MPI, compiladores, flags, afinidade e eventuais avisos. Não misture resultados de ambientes diferentes sem identificá-los.
- Trate custos de comunicação, balanceamento, memória e sincronização como hipóteses até medi-los ou obter evidências adicionais. Apresente cenários sem ganho também.

Os resultados históricos apresentados aqui não permitem calcular o ganho da versão otimizada: use [`comparison.csv` do job 843126](../results/job-843126/comparison.csv) para essa comparação.
