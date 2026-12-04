/* Diagnóstico: envolve as chamadas da implementação original sem editá-la.
 * Compile duas vezes: sem/com -DINSTRUMENT_OPTIMIZED. */
#define _GNU_SOURCE
#include <mpi.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "pin_mpi_cores.h"

/* Linux: CPUs permitidas à thread principal, antes e depois da região medida. */
#define CPU_LIST_LENGTH (CPU_SETSIZE * 6 + 1)
struct affinity_snapshot {
    int cpu;
    char cpus[CPU_LIST_LENGTH];
};
struct affinity_pair {
    struct affinity_snapshot before, after;
    int pinned_policy;
};
static struct affinity_pair affinity;
static int affinity_before_recorded;

static void capture_affinity(struct affinity_snapshot *snapshot)
{
    cpu_set_t set;
    CPU_ZERO(&set);
    if (sched_getaffinity(0, sizeof set, &set) != 0) {
        perror("sched_getaffinity");
        MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
    }
    snapshot->cpu = sched_getcpu();
    if (snapshot->cpu < 0 || snapshot->cpu >= CPU_SETSIZE || !CPU_ISSET(snapshot->cpu, &set)) {
        fprintf(stderr, "CPU atual indisponível ou fora da máscara de afinidade.\n");
        MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
    }
    size_t offset = 0;
    for (int cpu = 0; cpu < CPU_SETSIZE; ++cpu) {
        if (!CPU_ISSET(cpu, &set))
            continue;
        int written = snprintf(snapshot->cpus + offset, sizeof snapshot->cpus - offset,
                               "%s%d", offset ? "," : "", cpu);
        if (written < 0 || (size_t)written >= sizeof snapshot->cpus - offset) {
            fprintf(stderr, "Máscara de afinidade excede o buffer.\n");
            MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
        }
        offset += (size_t)written;
    }
}

static int phase_init(int *argc, char ***argv)
{
    int rc = MPI_Init(argc, argv);
    if (rc != MPI_SUCCESS) return rc;
    const char *policy = getenv("MATMUL_AFFINITY_POLICY");
    int selected = (!policy || strcmp(policy, "baseline") == 0) ? 0 :
                   (strcmp(policy, "pinned") == 0 ? 1 : -1);
    int minimum, maximum;
    /* Verificação coletiva evita que políticas inconsistentes bloqueiem o
     * comunicador local. Tudo ocorre antes da região cronometrada. */
    MPI_Allreduce(&selected, &minimum, 1, MPI_INT, MPI_MIN, MPI_COMM_WORLD);
    MPI_Allreduce(&selected, &maximum, 1, MPI_INT, MPI_MAX, MPI_COMM_WORLD);
    if (minimum < 0 || minimum != maximum) {
        fprintf(stderr, "Política de afinidade inválida ou inconsistente entre ranks.\n");
        MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
    }
    if (!selected) return rc;
    affinity.pinned_policy = 1;
    pin_distinct_physical_cores();
    return rc;
}

static int phase_barrier(MPI_Comm comm)
{
    /* O programa original já possui esta barreira, antes do início do tempo. */
    if (comm != MPI_COMM_WORLD || affinity_before_recorded) {
        fprintf(stderr, "Instrumentação incompatível com a barreira do programa.\n");
        MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
    }
    capture_affinity(&affinity.before);
    affinity_before_recorded = 1;
    return MPI_Barrier(comm);
}

/* broadcast, scatter, cálculo, gather, total original */
static double phase[5];
static double after_scatter;
static int calls[4];
static int total_recorded;

static int phase_bcast(void *buffer, int count, MPI_Datatype type, int root, MPI_Comm comm)
{
    double begin = MPI_Wtime();
    int rc = MPI_Bcast(buffer, count, type, root, comm);
    phase[0] = MPI_Wtime() - begin;
    ++calls[0];
    return rc;
}

static int phase_scatterv(const void *sendbuf, const int *counts, const int *displs,
                          MPI_Datatype sendtype, void *recvbuf, int recvcount,
                          MPI_Datatype recvtype, int root, MPI_Comm comm)
{
    double begin = MPI_Wtime();
    int rc = MPI_Scatterv(sendbuf, counts, displs, sendtype, recvbuf, recvcount,
                          recvtype, root, comm);
    after_scatter = MPI_Wtime();
    phase[1] = after_scatter - begin;
    ++calls[1];
    return rc;
}

static int phase_gatherv(const void *sendbuf, int sendcount, MPI_Datatype sendtype,
                         void *recvbuf, const int *counts, const int *displs,
                         MPI_Datatype recvtype, int root, MPI_Comm comm)
{
    double begin = MPI_Wtime();
    phase[2] = begin - after_scatter;
    int rc = MPI_Gatherv(sendbuf, sendcount, sendtype, recvbuf, counts, displs,
                         recvtype, root, comm);
    phase[3] = MPI_Wtime() - begin;
    ++calls[2];
    return rc;
}

static int phase_reduce(const void *sendbuf, void *recvbuf, int count,
                        MPI_Datatype type, MPI_Op op, int root, MPI_Comm comm)
{
    /* A única redução dos fontes é o MPI_MAX do tempo total local. */
    if (count != 1 || type != MPI_DOUBLE || op != MPI_MAX || root != 0 ||
        comm != MPI_COMM_WORLD || total_recorded) {
        fprintf(stderr, "Instrumentação incompatível com a redução do programa.\n");
        MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
    }
    phase[4] = *(const double *)sendbuf;
    total_recorded = 1;
    ++calls[3];
    return MPI_Reduce(sendbuf, recvbuf, count, type, op, root, comm);
}

static int phase_finalize(void)
{
    /* Invocado após a região medida, checksum e eventual gravação da matriz. */
    if (total_recorded) {
        int rank, size, name_length;
        char name[MPI_MAX_PROCESSOR_NAME] = {0};
        MPI_Comm_rank(MPI_COMM_WORLD, &rank);
        MPI_Comm_size(MPI_COMM_WORLD, &size);
        if (!affinity_before_recorded) {
            fprintf(stderr, "Rank %d: afinidade inicial não foi capturada.\n", rank);
            MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
        }
        capture_affinity(&affinity.after);
        for (int i = 0; i < 4; ++i) {
            if (calls[i] != 1) {
                fprintf(stderr, "Rank %d: sequência inesperada de fases.\n", rank);
                MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
            }
        }
        MPI_Get_processor_name(name, &name_length);
        name[MPI_MAX_PROCESSOR_NAME - 1] = '\0';
        double *all = rank == 0 ? malloc((size_t)size * 5 * sizeof *all) : NULL;
        char *names = rank == 0 ? malloc((size_t)size * MPI_MAX_PROCESSOR_NAME) : NULL;
        struct affinity_pair *affinities = rank == 0 ? malloc((size_t)size * sizeof *affinities) : NULL;
        if (rank == 0 && (!all || !names || !affinities)) {
            fprintf(stderr, "Falha ao alocar resultados das fases.\n");
            MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
        }
        MPI_Gather(phase, 5, MPI_DOUBLE, all, 5, MPI_DOUBLE, 0, MPI_COMM_WORLD);
        MPI_Gather(name, MPI_MAX_PROCESSOR_NAME, MPI_CHAR, names,
                   MPI_MAX_PROCESSOR_NAME, MPI_CHAR, 0, MPI_COMM_WORLD);
        MPI_Gather(&affinity, (int)sizeof affinity, MPI_BYTE, affinities,
                   (int)sizeof affinity, MPI_BYTE, 0, MPI_COMM_WORLD);
        if (rank == 0) {
            for (int p = 0; p < size; ++p) {
                double *v = all + (size_t)p * 5;
                printf("PHASE rank=%d host=%s broadcast=%.17g scatter=%.17g "
                       "compute=%.17g gather=%.17g total=%.17g "
                       "cpu_before=%d cpus_before=%s cpu_after=%d cpus_after=%s policy=%s\n", p,
                       names + (size_t)p * MPI_MAX_PROCESSOR_NAME,
                       v[0], v[1], v[2], v[3], v[4],
                       affinities[p].before.cpu, affinities[p].before.cpus,
                       affinities[p].after.cpu, affinities[p].after.cpus,
                       affinities[p].pinned_policy ? "pinned" : "baseline");
            }
        }
        free(all);
        free(names);
        free(affinities);
    }
    return MPI_Finalize();
}

/* O compilador inclui a fonte real e troca apenas estas chamadas. */
#define MPI_Init phase_init
#define MPI_Bcast phase_bcast
#define MPI_Barrier phase_barrier
#define MPI_Scatterv phase_scatterv
#define MPI_Gatherv phase_gatherv
#define MPI_Reduce phase_reduce
#define MPI_Finalize phase_finalize
#ifdef INSTRUMENT_OPTIMIZED
#include "../matmul_mpi_optimized.c"
#else
#include "../matmul_mpi.c"
#endif
