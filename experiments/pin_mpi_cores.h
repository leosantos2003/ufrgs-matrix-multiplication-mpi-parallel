/* Fixação opcional da thread principal em um núcleo físico distinto por rank
 * local. Usada somente pelo diagnóstico, depois de MPI_Init e antes dos dados. */
#ifndef PIN_MPI_CORES_H
#define PIN_MPI_CORES_H

#include <mpi.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>

static int topology_value(int cpu, const char *field)
{
    char path[160];
    snprintf(path, sizeof path, "/sys/devices/system/cpu/cpu%d/topology/%s", cpu, field);
    FILE *file = fopen(path, "r");
    int value;
    if (!file || fscanf(file, "%d", &value) != 1) {
        fprintf(stderr, "Não foi possível ler a topologia de CPU %d (%s).\n", cpu, field);
        if (file) fclose(file);
        MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
        return -1;
    }
    fclose(file);
    return value;
}

/* Encontrar um casamento entre ranks e núcleos permitidos. */
static int match_core(int rank, int core_count, const int *candidate, int *owner, int *seen)
{
    for (int core = 0; core < core_count; ++core) {
        if (candidate[(size_t)rank * CPU_SETSIZE + core] < 0 || seen[core])
            continue;
        seen[core] = 1;
        if (owner[core] < 0 || match_core(owner[core], core_count, candidate, owner, seen)) {
            owner[core] = rank;
            return 1;
        }
    }
    return 0;
}

static void pin_distinct_physical_cores(void)
{
    MPI_Comm local;
    int local_rank, local_size, world_rank;
    MPI_Comm_rank(MPI_COMM_WORLD, &world_rank);
    MPI_Comm_split_type(MPI_COMM_WORLD, MPI_COMM_TYPE_SHARED, world_rank, MPI_INFO_NULL, &local);
    MPI_Comm_rank(local, &local_rank);
    MPI_Comm_size(local, &local_size);

    cpu_set_t allowed;
    CPU_ZERO(&allowed);
    if (sched_getaffinity(0, sizeof allowed, &allowed) != 0) {
        perror("sched_getaffinity antes da fixação");
        MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
    }
    cpu_set_t *all = local_rank == 0 ? malloc((size_t)local_size * sizeof *all) : NULL;
    int *assignment = local_rank == 0 ? malloc((size_t)local_size * sizeof *assignment) : NULL;
    if (local_rank == 0 && (!all || !assignment)) {
        fprintf(stderr, "Falha ao alocar máscaras para fixação.\n");
        MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
    }
    MPI_Gather(&allowed, (int)sizeof allowed, MPI_BYTE, all, (int)sizeof allowed,
               MPI_BYTE, 0, local);
    if (local_rank == 0) {
        int package[CPU_SETSIZE], core_id[CPU_SETSIZE], owner[CPU_SETSIZE], seen[CPU_SETSIZE];
        int core_count = 0;
        int *candidate = malloc((size_t)local_size * CPU_SETSIZE * sizeof *candidate);
        if (!candidate) {
            fprintf(stderr, "Falha ao alocar candidatos de afinidade.\n");
            MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
        }
        for (size_t i = 0; i < (size_t)local_size * CPU_SETSIZE; ++i)
            candidate[i] = -1;
        for (int cpu = 0; cpu < CPU_SETSIZE; ++cpu) {
            int available = 0;
            for (int rank = 0; rank < local_size; ++rank)
                available |= CPU_ISSET(cpu, &all[rank]) != 0;
            if (!available) continue;
            int pkg = topology_value(cpu, "physical_package_id");
            int id = topology_value(cpu, "core_id");
            int core = 0;
            while (core < core_count && (package[core] != pkg || core_id[core] != id)) ++core;
            if (core == core_count) {
                package[core] = pkg;
                core_id[core] = id;
                owner[core] = -1;
                ++core_count;
            }
            for (int rank = 0; rank < local_size; ++rank) {
                int *value = &candidate[(size_t)rank * CPU_SETSIZE + core];
                if (CPU_ISSET(cpu, &all[rank]) && *value < 0) *value = cpu;
            }
        }
        for (int rank = 0; rank < local_size; ++rank) {
            for (int c = 0; c < core_count; ++c) seen[c] = 0;
            if (!match_core(rank, core_count, candidate, owner, seen)) {
                fprintf(stderr, "Não há núcleos físicos distintos permitidos para todos os ranks locais.\n");
                MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
            }
        }
        for (int rank = 0; rank < local_size; ++rank) assignment[rank] = -1;
        for (int c = 0; c < core_count; ++c)
            if (owner[c] >= 0) assignment[owner[c]] = candidate[(size_t)owner[c] * CPU_SETSIZE + c];
        free(candidate);
    }
    int selected = -1;
    MPI_Scatter(assignment, 1, MPI_INT, &selected, 1, MPI_INT, 0, local);
    free(all);
    free(assignment);
    if (selected < 0 || selected >= CPU_SETSIZE || !CPU_ISSET(selected, &allowed)) {
        fprintf(stderr, "Rank %d: CPU selecionada inválida.\n", world_rank);
        MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
    }
    cpu_set_t pinned;
    CPU_ZERO(&pinned);
    CPU_SET(selected, &pinned);
    if (sched_setaffinity(0, sizeof pinned, &pinned) != 0) {
        perror("sched_setaffinity");
        MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
    }
    MPI_Comm_free(&local);
}
#endif
