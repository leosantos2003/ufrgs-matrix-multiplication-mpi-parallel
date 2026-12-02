### Multiplicação de Matrizes em C: sequencial vs. paralelo com MPI

- Matrizes quadradas de dimensão N × N.
- Elementos do tipo double.
- Alocação dinâmica e contígua de memória.
- Inicialização determinística das matrizes.
- Algoritmo clássico com três laços aninhados.
- Medição do tempo de execução.
- Checksum e exportação binária opcional para validação.

Sequencial:

- Compilar: `gcc -O3 -Wall -Wextra matmul_seq.c -o matmul_seq`
- Rodar: `./matmul_seq 1024`

Paralelo:

- Compilar:
```
mpicc -O3 -march=native -Wall -Wextra -Wpedantic -std=c11 \
  matmul_mpi.c -o matmul_mpi
```

- Rodar: `mpirun -np 4 ./matmul_mpi 1024 resultado.bin`

Prompt utilizado ao GPT-5.6 Luna Light através da extensão Codex no VSCode:
```
Produzir uma implementação MPI de alto desempenho do código C fornecido.
```