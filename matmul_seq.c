#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

/* As matrizes são armazenadas na ordem linha por linha. */
static void multiply(const double *a, const double *b, double *c, size_t n)
{
    for (size_t i = 0; i < n; ++i) {
        for (size_t j = 0; j < n; ++j) {
            double sum = 0.0;
            for (size_t k = 0; k < n; ++k) {
                sum += a[i * n + k] * b[k * n + j];
            }
            c[i * n + j] = sum;
        }
    }
}

static double elapsed(struct timespec start, struct timespec end)
{
    return (double)(end.tv_sec - start.tv_sec)
         + (double)(end.tv_nsec - start.tv_nsec) * 1e-9;
}

int main(int argc, char **argv)
{
    if (argc != 2 && argc != 3) {
        fprintf(stderr, "Uso: %s N [output.bin]\n", argv[0]);
        return EXIT_FAILURE;
    }

    char *end;
    errno = 0;
    unsigned long long value = strtoull(argv[1], &end, 10);
    if (argv[1][0] < '0' || argv[1][0] > '9' || *end != '\0' ||
        errno != 0 || value == 0 || value > SIZE_MAX) {
        fprintf(stderr, "Dimensão inválida de matriz.\n");
        return EXIT_FAILURE;
    }
    size_t n = (size_t)value;
    if (n > SIZE_MAX / n || n * n > SIZE_MAX / sizeof(double)) {
        fprintf(stderr, "Tamanho da matriz é grande demais\n");
        return EXIT_FAILURE;
    }
    size_t count = n * n;
    double *a = malloc(count * sizeof *a);
    double *b = malloc(count * sizeof *b);
    double *c = malloc(count * sizeof *c);
    if (!a || !b || !c) {
        fprintf(stderr, "Alocação de memória falhou.\n");
        free(a); free(b); free(c);
        return EXIT_FAILURE;
    }

    /* Inicialização determinística, independente do número de processos. */
    for (size_t i = 0; i < count; ++i) {
        a[i] = (double)(i % 17 + 1);
        b[i] = (double)(i % 13 + 2);
    }

    struct timespec start, end_time;
    int status = EXIT_FAILURE;
    if (clock_gettime(CLOCK_MONOTONIC, &start) != 0) {
        perror("clock_gettime");
        goto cleanup;
    }
    multiply(a, b, c, n);
    if (clock_gettime(CLOCK_MONOTONIC, &end_time) != 0) {
        perror("clock_gettime");
        goto cleanup;
    }

    double checksum = 0.0;
    for (size_t i = 0; i < count; ++i) {
        checksum += c[i];
    }
    printf("N = %zu\nTempo (segundos) = %.9f\nChecksum = %.17g\n", n,
           elapsed(start, end_time), checksum);

    /* Resultado completo opcional para validação elemento a elemento, fora da medição de tempo. */
    if (argc == 3) {
        FILE *out = fopen(argv[2], "wb");
        if (!out) {
            perror("fopen");
            goto cleanup;
        }
        size_t written = fwrite(c, sizeof *c, count, out);
        int close_status = fclose(out);
        if (written != count || close_status != 0) {
            fprintf(stderr, "Erro escrevendo arquivo de saída.\n");
            goto cleanup;
        }
    }
    status = EXIT_SUCCESS;

cleanup:
    free(a); free(b); free(c);
    return status;
}