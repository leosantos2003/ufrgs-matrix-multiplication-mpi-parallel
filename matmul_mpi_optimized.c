#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <limits.h>
#include <mpi.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static void usage(const char *program)
{
    fprintf(stderr, "Uso: %s N [output.bin]\n", program);
}

/* C = A * B, com B armazenada de forma transposta: bt[j*n + k] == B[k*n + j]. */
static void multiply_rows(const double *a, const double *bt, double *c,
                          size_t rows, size_t n)
{
    for (size_t i = 0; i < rows; ++i) {
        const double *ai = a + i * n;
        double *ci = c + i * n;
        size_t j = 0;
        /* Quatro produtos escalares compartilham a leitura da linha de A. */
        for (; n - j >= 4; j += 4) {
            const double *bt0 = bt + j * n;
            const double *bt1 = bt0 + n;
            const double *bt2 = bt1 + n;
            const double *bt3 = bt2 + n;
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
        }
        for (; j < n; ++j) {
            const double *btj = bt + j * n;
            double sum = 0.0;
            for (size_t k = 0; k < n; ++k)
                sum += ai[k] * btj[k];
            ci[j] = sum;
        }
    }
}

static int parse_dimension(const char *text, size_t *n)
{
    char *end;
    errno = 0;
    unsigned long long value = strtoull(text, &end, 10);
    if (text[0] < '0' || text[0] > '9' || *end != '\0' || errno != 0 ||
        value == 0 || value > SIZE_MAX)
        return 0;
    *n = (size_t)value;
    return *n <= (size_t)INT_MAX && *n <= SIZE_MAX / *n &&
           *n * *n <= (size_t)INT_MAX;
}

int main(int argc, char **argv)
{
    int rank, size;
    MPI_Init(&argc, &argv);
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);

    size_t n = 0;
    int valid = argc == 2 || argc == 3;
    if (valid)
        valid = parse_dimension(argv[1], &n);
    if (!valid) {
        if (rank == 0) {
            usage(argv[0]);
            fprintf(stderr, "N deve ser positivo, e N*N deve caber na contagem de inteiros do MPI.\n");
        }
        MPI_Finalize();
        return EXIT_FAILURE;
    }

    const size_t count = n * n;
    int *counts = malloc((size_t)size * sizeof *counts);
    int *displacements = malloc((size_t)size * sizeof *displacements);
    if (!counts || !displacements) {
        fprintf(stderr, "Rank %d: alocação de metadados falhou.\n", rank);
        MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
    }

    size_t offset = 0;
    for (int p = 0; p < size; ++p) {
        size_t rows = n / (size_t)size + ((size_t)p < n % (size_t)size);
        size_t elements = rows * n;
        counts[p] = (int)elements;
        displacements[p] = (int)offset;
        offset += elements;
    }
    int local_count = counts[rank];
    size_t local_rows = (size_t)local_count / n;

    double *a = NULL, *bt = NULL, *c = NULL;
    if (rank == 0) {
        a = malloc(count * sizeof *a);
        bt = malloc(count * sizeof *bt);
        c = malloc(count * sizeof *c);
        if (!a || !bt || !c) {
            fprintf(stderr, "Alocação de memória falhou no rank 0.\n");
            MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
        }
        for (size_t i = 0; i < count; ++i)
            a[i] = (double)(i % 17 + 1);
        for (size_t i = 0; i < n; ++i)
            for (size_t j = 0; j < n; ++j)
                bt[j * n + i] = (double)((i * n + j) % 13 + 2);
    } else {
        bt = malloc(count * sizeof *bt);
    }
    /* malloc(0) pode, legitimamente, retornar NULL quando há mais ranks do que linhas. */
    size_t local_alloc = local_count > 0 ? (size_t)local_count : 1;
    double *local_a = malloc(local_alloc * sizeof *local_a);
    double *local_c = malloc(local_alloc * sizeof *local_c);
    if (!bt || !local_a || !local_c)
        MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);

    MPI_Barrier(MPI_COMM_WORLD);
    double start = MPI_Wtime();
    MPI_Bcast(bt, (int)count, MPI_DOUBLE, 0, MPI_COMM_WORLD);
    MPI_Scatterv(a, counts, displacements, MPI_DOUBLE,
                 local_a, local_count, MPI_DOUBLE, 0, MPI_COMM_WORLD);
    multiply_rows(local_a, bt, local_c, local_rows, n);
    MPI_Gatherv(local_c, local_count, MPI_DOUBLE,
                c, counts, displacements, MPI_DOUBLE, 0, MPI_COMM_WORLD);
    double local_elapsed = MPI_Wtime() - start;
    double elapsed;
    MPI_Reduce(&local_elapsed, &elapsed, 1, MPI_DOUBLE, MPI_MAX, 0,
               MPI_COMM_WORLD);

    int status = EXIT_SUCCESS;
    if (rank == 0) {
        double checksum = 0.0;
        for (size_t i = 0; i < count; ++i)
            checksum += c[i];
        printf("N = %zu\nProcessos = %d\nTempo (segundos) = %.9f\nChecksum = %.17g\n",
               n, size, elapsed, checksum);
        if (argc == 3) {
            FILE *out = fopen(argv[2], "wb");
            int write_ok = out != NULL;
            if (write_ok)
                write_ok = fwrite(c, sizeof *c, count, out) == count;
            if (out && fclose(out) != 0)
                write_ok = 0;
            if (!write_ok) {
                perror("output");
                status = EXIT_FAILURE;
            }
        }
    }

    free(a); free(bt); free(c); free(local_a); free(local_c);
    free(counts); free(displacements);
    MPI_Finalize();
    return status;
}