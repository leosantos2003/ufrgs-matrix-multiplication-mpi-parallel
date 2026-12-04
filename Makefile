CC = gcc
MPICC = mpicc
CFLAGS ?= -O3 -std=c11 -Wall -Wextra -Wpedantic
BUILD_DIR ?= build

.PHONY: all instrumented clean
all: $(BUILD_DIR)/matmul_seq $(BUILD_DIR)/matmul_mpi $(BUILD_DIR)/matmul_mpi_optimized

$(BUILD_DIR):
	mkdir -p $@

$(BUILD_DIR)/matmul_seq: matmul_seq.c | $(BUILD_DIR)
	$(CC) $(CFLAGS) $< -o $@

$(BUILD_DIR)/matmul_mpi: matmul_mpi.c | $(BUILD_DIR)
	$(MPICC) $(CFLAGS) $< -o $@

$(BUILD_DIR)/matmul_mpi_optimized: matmul_mpi_optimized.c | $(BUILD_DIR)
	$(MPICC) $(CFLAGS) $< -o $@

instrumented: $(BUILD_DIR)/matmul_mpi_phases $(BUILD_DIR)/matmul_mpi_optimized_phases

$(BUILD_DIR)/matmul_mpi_phases: experiments/matmul_mpi_phases.c experiments/pin_mpi_cores.h matmul_mpi.c | $(BUILD_DIR)
	$(MPICC) $(CFLAGS) $< -o $@

$(BUILD_DIR)/matmul_mpi_optimized_phases: experiments/matmul_mpi_phases.c experiments/pin_mpi_cores.h matmul_mpi_optimized.c | $(BUILD_DIR)
	$(MPICC) $(CFLAGS) -DINSTRUMENT_OPTIMIZED $< -o $@

clean:
	rm -f $(BUILD_DIR)/matmul_seq $(BUILD_DIR)/matmul_mpi $(BUILD_DIR)/matmul_mpi_optimized $(BUILD_DIR)/matmul_mpi_phases $(BUILD_DIR)/matmul_mpi_optimized_phases
