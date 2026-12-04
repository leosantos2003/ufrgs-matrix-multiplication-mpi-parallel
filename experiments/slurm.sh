#!/bin/bash
#SBATCH --job-name=matmul-avaliacao
#SBATCH --partition=hype
#SBATCH --nodes=2
#SBATCH --ntasks-per-node=8
#SBATCH --cpus-per-task=1
#SBATCH --exclusive
#SBATCH --time=04:00:00
#SBATCH --output=matmul-%j.out
#SBATCH --error=matmul-%j.err

set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Execute sbatch a partir da raiz do projeto}"
# Carregue aqui os módulos do compilador e MPI disponíveis no PCAD, se necessário.
make -B all
python3 experiments/run.py --launcher slurm --output "results/job-${SLURM_JOB_ID}" \
  --sizes "${SIZES:-256,512,1024}" --nodes "${NODES:-1,2}" \
  --processes "${PROCESSES:-1,2,4,8}" --repetitions "${REPETITIONS:-5}" \
  --srun-options="${SRUN_OPTIONS:-}"
python3 experiments/analyze.py "results/job-${SLURM_JOB_ID}"
Rscript experiments/plot.R "results/job-${SLURM_JOB_ID}"
printf '%s\n' 'Coleta, análise e gráficos concluídos.' > "results/job-${SLURM_JOB_ID}/FINISHED"
