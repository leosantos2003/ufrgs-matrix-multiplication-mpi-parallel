# Como funciona `matmul_mpi.c`

O arquivo [`matmul_mpi.c`](../matmul_mpi.c) implementa `C = A × B` para matrizes quadradas `N × N` de `double`, usando MPI e decomposição por linhas. A matriz é armazenada de forma contígua, em ordem de linhas. A implementação foi gerada por IA e é a referência paralela; a alteração feita na versão otimizada está descrita em [Otimização do núcleo local](OTIMIZACAO_NUCLEO_LOCAL.md).

## Entrada e inicialização

O programa recebe a dimensão `N` e, opcionalmente, o caminho de um arquivo para exportar `C`:

```text
matmul_mpi N [output.bin]
```

`N` deve ser positivo e `N²` deve caber nas contagens MPI representadas por `int`. Após `MPI_Init`, cada processo obtém seu **rank** e a quantidade total de processos. O rank 0 aloca as matrizes completas e as inicializa de forma determinística; assim, a entrada independe do número de processos e coincide com a da versão sequencial:

- `A[i] = i % 17 + 1`, onde `i` é o índice linear em ordem de linhas.
- `B[i] = i % 13 + 2`, com o mesmo significado de índice.

O rank 0 constrói diretamente uma cópia transposta `bt`, de modo que `bt[j*N + k] = B[k*N + j]`. Todos os outros ranks alocam espaço para receber `bt`. A transposição permite ler contiguamente tanto uma linha de `A` como a coluna correspondente de `B` durante cada produto escalar.

## Distribuição e cálculo

Para `P` processos, as linhas são divididas assim:

```text
linhas(rank) = N / P + (rank < N % P ? 1 : 0)
```

A divisão inteira dá a base e os primeiros `N % P` ranks recebem uma linha extra. Portanto, a quantidade de linhas difere em no máximo uma entre ranks; se `P > N`, alguns ranks não recebem linhas. Os vetores `counts` e `displacements` registram a quantidade e a posição **em elementos `double`** para cada rank.

Após uma barreira de sincronização, os passos são:

1. `MPI_Bcast`: envia `bt` completa do rank 0 a todos os ranks.
2. `MPI_Scatterv`: distribui as linhas de `A` conforme `counts` e `displacements`.
3. `multiply_rows`: calcula as linhas locais de `C`. Para cada linha local `i` e coluna `j`, acumula `A[i,k] * bt[j,k]` para `k = 0, ..., N-1`.
4. `MPI_Gatherv`: reúne as linhas locais de `C` no rank 0.

A operação tem custo aritmético proporcional a `N³`; em uma distribuição equilibrada, cada rank calcula aproximadamente `N³/P` produtos. Não há comunicação dentro dos três laços do cálculo local. A transposição melhora a contiguidade dos acessos, mas não elimina necessariamente os custos de cache ou garante vetorização.

## Medição e saída

Cada rank inicia `MPI_Wtime()` depois da barreira e para o relógio após `MPI_Gatherv`. Uma redução com `MPI_MAX` faz o rank 0 imprimir o maior tempo local da região. O tempo inclui broadcast, distribuição, cálculo e reunião; **não inclui** inicialização MPI, alocação, inicialização das matrizes, transposição, barreira inicial, redução final, checksum, exportação nem finalização MPI.

O rank 0 soma os elementos de `C` e imprime dimensão, número de processos, tempo em segundos e checksum. Se um arquivo for solicitado, escreve `N²` valores `double` contíguos, em ordem de linhas e no formato nativo da máquina, sem cabeçalho. O checksum ajuda a detectar divergências, mas não prova corretude elemento a elemento. O coletor do projeto compara o arquivo completo com a saída sequencial antes das medições.

## Memória e limitações

Cada processo possui uma cópia completa de `bt`: `N² × sizeof(double)` bytes por rank. O rank 0 também mantém `A` e `C` completas, além de seus buffers locais; os demais mantêm seus buffers de linhas locais. Consequentemente, aumentar `P` aumenta a memória agregada ocupada por cópias de `bt`.

O rank 0 concentra a inicialização e a reunião do resultado. À medida que o trabalho por rank diminui, o custo dos coletivos e da sincronização pode tornar-se relevante. Essas são hipóteses a investigar, não gargalos comprovados para toda configuração. Os possíveis caminhos de melhoria estão em [Oportunidades de otimização](OPORTUNIDADES_OTIMIZACAO.md).

A comparação com [`matmul_seq.c`](../matmul_seq.c) exige cuidado: o sequencial mede apenas a multiplicação e acessa `B` por colunas, enquanto o MPI mede também as comunicações e usa `B` transposta. Assim, o speedup observado combina efeitos de paralelismo, comunicação e organização dos acessos à memória; nenhum dos tempos corresponde à duração total do programa.

A implementação MPI foi documentada como gerada com GPT-5.6 Luna Light, pela extensão Codex no VSCode, usando o prompt: “Produzir uma implementação MPI de alto desempenho do código C fornecido.”
