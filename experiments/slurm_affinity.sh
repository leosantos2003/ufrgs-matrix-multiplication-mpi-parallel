#!/bin/bash
#SBATCH --job-name=matmul-afinidade
#SBATCH --partition=hype
#SBATCH --nodes=2
#SBATCH --ntasks-per-node=8
#SBATCH --cpus-per-task=1
#SBATCH --exclusive
#SBATCH --time=00:10:00
#SBATCH --output=matmul-afinidade-%j.out
#SBATCH --error=matmul-afinidade-%j.err

set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Execute sbatch a partir da raiz do projeto}"
# Carregue aqui os módulos do compilador e MPI, se necessário.
make -B instrumented build/matmul_seq
python3 experiments/run_phases.py --launcher slurm --output "results/affinity-job-${SLURM_JOB_ID}" \
  --sizes "${SIZES:-1024}" --nodes "${NODES:-1,2}" \
  --processes "${PROCESSES:-4,8}" --repetitions "${REPETITIONS:-5}" \
  --policies baseline,pinned --srun-options="${SRUN_OPTIONS:-}"
