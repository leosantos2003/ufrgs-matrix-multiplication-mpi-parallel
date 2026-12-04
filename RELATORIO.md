# Trabalho 3 — Multiplicação de matrizes com MPI

## Aplicação e implementação de referência

A aplicação calcula `C = A × B` para matrizes quadradas de dimensão `N`, com elementos `double`. As entradas são iguais nas três versões: sequencial, MPI gerada por IA e MPI otimizada. Para cada índice linear `i` em ordem de linhas, `A[i] = i % 17 + 1` e `B[i] = i % 13 + 2`. O cálculo realiza trabalho proporcional a `N³`.

A referência MPI foi documentada como gerada com **GPT-5.6 Luna Light**, pela extensão Codex no VSCode, a partir do código C sequencial e do prompt: “Produzir uma implementação MPI de alto desempenho do código C fornecido.”

Na solução da IA, o processo 0 gera `A` e a transposta de `B`. A matriz transposta é difundida com `MPI_Bcast`, e as linhas de `A` são distribuídas com `MPI_Scatterv`. Cada processo calcula suas linhas de `C`, reunidas com `MPI_Gatherv`. A divisão equilibra o número de linhas: a diferença entre processos é de, no máximo, uma. A transposição permite acessar sequencialmente os dados dos produtos escalares.

## Otimização

Na referência, cada elemento de `C` é calculado separadamente, percorrendo novamente a mesma linha de `A` para cada coluna. A versão otimizada calcula **quatro elementos da mesma linha simultaneamente**: em cada iteração, reutiliza um elemento de `A` em quatro produtos e mantém quatro acumuladores independentes. Isso reduz leituras repetidas de `A` no código e oferece mais operações independentes ao processador. As últimas até três colunas usam o cálculo escalar. O benefício efetivo depende do compilador e da hierarquia de memória; não se pressupõe vetorização específica.

Na referência, o trecho abaixo calcula uma coluna por vez. Para cada coluna `j`, `ai` aponta para a linha local de `A` e `btj` aponta para a linha correspondente de `B` transposta:

```c
for (size_t j = 0; j < n; ++j) {
    const double *btj = bt + j * n;
    double sum = 0.0;
    for (size_t k = 0; k < n; ++k)
        sum += ai[k] * btj[k];
    ci[j] = sum;
}
```

Na versão otimizada, o trecho central percorre quatro colunas por vez. Os ponteiros `bt0` a `bt3` apontam para as respectivas linhas de `B` transposta:

```c
double sum0 = 0.0, sum1 = 0.0, sum2 = 0.0, sum3 = 0.0;
for (size_t k = 0; k < n; ++k) {
    double aik = ai[k];
    sum0 += aik * bt0[k];
    sum1 += aik * bt1[k];
    sum2 += aik * bt2[k];
    sum3 += aik * bt3[k];
}
ci[j] = sum0;
ci[j + 1] = sum1;
ci[j + 2] = sum2;
ci[j + 3] = sum3;
```

A distribuição, os coletivos, a entrada e o trecho cronometrado permanecem iguais nas duas versões MPI. A comparação mostra o efeito da alteração no tempo total medido, que inclui comunicação; ela **não mede isoladamente** quanto da melhora veio da reutilização de `A`, dos acumuladores independentes ou de outras decisões do compilador e do processador. A referência replica `B` transposta em todos os processos e concentra distribuição e coleta no processo 0; esses custos e a espera nos coletivos podem limitar os ganhos quando o trabalho local diminui.

## Metodologia

O experimento principal foi o job **843126** na partição Hype do PCAD, nos nodos `hype3` e `hype5` (Intel Xeon E5-2650 v3, 20 núcleos físicos por nodo), com GCC 12.2.0, Open MPI 4.1.4 e compilação `-O3`. Foi usada a configuração MPI `pml=ob1`, `btl=self,vader,tcp` e `srun --mpi=pmix`. Solicitou-se afinidade a núcleos, mas as máscaras efetivas não foram registradas nesse job.

Foram testados `N = 256, 512, 1024`, 1, 2, 4 e 8 processos em um nodo e 2, 4 e 8 processos em dois nodos. As 45 configurações — três sequenciais e 21 para cada versão MPI — tiveram cinco repetições, em ordem embaralhada dentro de cada repetição. Antes da medição, a matriz completa de cada configuração MPI foi comparada com a sequencial, com tolerâncias relativa de `10⁻¹²` e absoluta de `10⁻⁹`; todas passaram. Durante a coleta também se verificou o checksum. Essa validação cobre as entradas usadas no experimento.

O tempo MPI é o maior tempo local entre os processos, incluindo difusão, distribuição, cálculo e coleta. Inicialização, transposição, alocação e escrita do resultado ficam fora da medição. O sequencial mede apenas a multiplicação e acessa `B` por colunas. Portanto, o **speedup** `tempo sequencial / tempo MPI` também reflete diferenças de acesso à memória e de regiões medidas; não deve ser atribuído apenas ao paralelismo. O **ganho** `tempo MPI da IA / tempo MPI otimizada` compara as duas versões paralelas em condições equivalentes.

## Resultados

Os tempos abaixo são médias ± desvios padrão, em milissegundos; os speedups aparecem na ordem IA / otimizada. As médias sequenciais foram **35,19 ± 1,27 ms**, **288,80 ± 16,19 ms** e **2240,39 ± 55,13 ms**, respectivamente para `N = 256`, `512` e `1024`.

| N | Nodos | Processos | MPI IA (ms) | MPI otimizada (ms) | Speedup IA / otimizada | Ganho |
|---:|---:|---:|---:|---:|---:|---:|
| 256 | 1 | 1 | 16,99 ± 0,36 | 7,29 ± 1,38 | 2,07 / 4,83 | 2,33 |
| 256 | 1 | 2 | 9,07 ± 0,17 | 4,71 ± 0,65 | 3,88 / 7,47 | 1,93 |
| 256 | 1 | 4 | 5,59 ± 0,36 | 2,80 ± 0,23 | 6,30 / 12,59 | 2,00 |
| 256 | 1 | 8 | 3,68 ± 0,13 | 2,33 ± 0,27 | 9,55 / 15,09 | 1,58 |
| 256 | 2 | 2 | 18,20 ± 0,16 | 13,27 ± 0,59 | 1,93 / 2,65 | 1,37 |
| 256 | 2 | 4 | 18,07 ± 0,64 | 15,76 ± 0,26 | 1,95 / 2,23 | 1,15 |
| 256 | 2 | 8 | 25,81 ± 0,13 | 24,90 ± 0,55 | 1,36 / 1,41 | 1,04 |
| 512 | 1 | 1 | 134,80 ± 1,18 | 56,56 ± 8,02 | 2,14 / 5,11 | 2,38 |
| 512 | 1 | 2 | 69,74 ± 0,38 | 33,88 ± 3,80 | 4,14 / 8,52 | 2,06 |
| 512 | 1 | 4 | 41,06 ± 1,68 | 18,07 ± 0,80 | 7,03 / 15,98 | 2,27 |
| 512 | 1 | 8 | 24,55 ± 0,65 | 13,14 ± 2,19 | 11,76 / 21,98 | 1,87 |
| 512 | 2 | 2 | 104,37 ± 1,47 | 60,10 ± 0,90 | 2,77 / 4,81 | 1,74 |
| 512 | 2 | 4 | 75,84 ± 1,26 | 55,12 ± 0,59 | 3,81 / 5,24 | 1,38 |
| 512 | 2 | 8 | 108,70 ± 1,03 | 96,92 ± 1,51 | 2,66 / 2,98 | 1,12 |
| 1024 | 1 | 1 | 1074,48 ± 0,81 | 355,63 ± 10,24 | 2,09 / 6,30 | 3,02 |
| 1024 | 1 | 2 | 546,16 ± 2,52 | 186,64 ± 5,81 | 4,10 / 12,00 | 2,93 |
| 1024 | 1 | 4 | 311,97 ± 22,09 | 167,94 ± 30,59 | 7,18 / 13,34 | 1,86 |
| 1024 | 1 | 8 | 190,75 ± 5,17 | 121,14 ± 27,52 | 11,75 / 18,49 | 1,57 |
| 1024 | 2 | 2 | 677,19 ± 1,55 | 313,01 ± 4,56 | 3,31 / 7,16 | 2,16 |
| 1024 | 2 | 4 | 421,87 ± 4,99 | 238,86 ± 5,56 | 5,31 / 9,38 | 1,77 |
| 1024 | 2 | 8 | 500,41 ± 8,46 | 401,43 ± 6,50 | 4,48 / 5,58 | 1,25 |

A otimizada foi mais rápida **em média nas 21 configurações**, com ganho de **1,04× a 3,02×**. O maior ganho ocorreu para `N = 1024`, um nodo e um processo: de 1074,48 para 355,63 ms. O menor ocorreu para `N = 256`, dois nodos e oito processos: de 25,81 para 24,90 ms, redução de cerca de 3,5%. Não houve caso de média pior para a otimizada nesta coleta.

Os gráficos comparam os speedups para `N = 1024`. As barras representam intervalos bootstrap percentis de 95%, calculados por reamostragem independente das cinco observações de cada grupo. Como há poucas repetições em uma única alocação, esses intervalos devem ser interpretados com cautela. As escalas verticais são diferentes entre os gráficos.

![Speedup sobre o sequencial para N igual a 1024 em um nodo](figuras-relatorio/speedup_n1024_nodos1.png)

![Speedup sobre o sequencial para N igual a 1024 em dois nodos](figuras-relatorio/speedup_n1024_nodos2.png)

## Escalabilidade e limitações

Em um nodo, aumentar o número de processos reduziu o tempo das duas versões nos três tamanhos. Para `N = 1024`, a otimizada passou de 355,63 ms com um processo para 121,14 ms com oito: aceleração de **2,94×** em relação a si própria com um processo. Entretanto, houve variabilidade: o desvio padrão nesse último caso foi 27,52 ms.

Em dois nodos, oito processos foram mais lentos que quatro nas duas versões e nos três tamanhos. Para `N = 1024`, a otimizada passou de 238,86 para 401,43 ms, aumento de **68%**. O ganho do cálculo local fica menos relevante quando comunicação e espera passam a ocupar uma fração maior do tempo.

O diagnóstico separado **843149**, com código instrumentado e outra alocação, oferece evidência dessa limitação: para `N = 1024` e dois nodos, ao passar de quatro para oito processos na versão otimizada, a média de broadcast mais distribuição, no rank de maior tempo total local de cada execução, subiu de **112,24 para 324,30 ms**, enquanto o cálculo aproximado caiu de **86,49 para 53,79 ms**. Tempos em coletivos também incluem possíveis esperas por outros processos; os dados não isolam rede, afinidade ou algoritmo MPI como causa.

No job **843301**, também instrumentado, comparou-se a política de afinidade do ambiente com a fixação da thread principal de cada processo a uma CPU lógica de um núcleo físico distinto dos demais processos no mesmo nodo. Para `N = 1024` e dois nodos, com a versão otimizada e cinco repetições por configuração, os tempos totais médios sem e com fixação foram, respectivamente, **234,51 ± 0,95 ms e 237,89 ± 2,22 ms** com quatro processos e **403,81 ± 9,95 ms e 433,17 ± 9,72 ms** com oito. Essa fixação não melhorou o tempo médio nem eliminou a degradação ao passar de quatro para oito processos. Ela usou núcleos do mesmo socket em cada nodo e pode afetar a localização da memória; portanto, o resultado não descarta benefícios de outras políticas de afinidade ou NUMA. As medições de cada configuração foram feitas na mesma alocação e não garantem o mesmo comportamento em outros nodos ou horários.

## Conclusão e reprodução

A versão com reutilização de dados e quatro acumuladores teve tempo médio menor nas 21 configurações avaliadas. A comparação indica benefício da alteração do núcleo local, sem quantificar separadamente seus mecanismos. Adicionar processos entre nodos não garantiu melhor desempenho; o diagnóstico por fase indica contribuição de comunicação e espera nos coletivos para a limitação observada.

Para reproduzir a avaliação, compile as três versões com `-O3 -std=c11`, usando GCC para a sequencial e `mpicc` para as versões MPI. Na partição Hype, reserve até dois nodos com Slurm e execute a grade descrita na metodologia, usando as mesmas entradas determinísticas e opções MPI. Faça cinco medições por configuração e compare cada matriz resultante com a sequencial antes da coleta. Os dados brutos e os códigos são necessários para repetir e conferir o experimento.
