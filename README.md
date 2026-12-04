# Multiplicação de matrizes: sequencial e MPI

Projeto de Programação Paralela que compara `matmul_seq.c` e `matmul_mpi.c` para matrizes quadradas de `double`. A avaliação coleta tempos em diferentes tamanhos, números de processos e nodos, valida os resultados e gera gráficos de tempo e speedup. A versão MPI otimizada ainda não foi implementada.

## Uso rápido

Requisitos: GCC, MPI (`mpicc`), Python 3.9 ou superior e R com suporte a PNG e SVG. No PCAD, a compilação e os experimentos devem ocorrer em nodos de computação.

```bash
make all
./build/matmul_seq 512
mpirun -np 4 ./build/matmul_mpi 512
```

Os comandos acima são para execução local. Para o PCAD, consulte o [tutorial da Hype](TUTORIAL_HYPE.md); o script [`experiments/slurm.sh`](../experiments/slurm.sh) compila e executa a coleta dentro de um job Slurm.

## Documentação

- [Código MPI](MATMUL_MPI.md): dados, distribuição, comunicação e limites da medição.
- [Teste no Hype e próximos experimentos](AVALIACAO_HYPE.md): resultados do job 842740 e instruções para continuar.
- [Tutorial da Hype](TUTORIAL_HYPE.md): acesso, cópia, submissão e recuperação dos dados.
- [Oportunidades de otimização](OPORTUNIDADES_OTIMIZACAO.md): hipóteses e formas de avaliação.

Cada job salva dados em `results/job-ID/`: `raw.csv`, `summary.csv`, metadados, logs e gráficos. Essa pasta está ignorada pelo Git; preserve os dados brutos e os logs do Slurm para a entrega.