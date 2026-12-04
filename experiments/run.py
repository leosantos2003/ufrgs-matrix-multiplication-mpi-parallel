#!/usr/bin/env python3
"""Collect individual measurements; no third-party Python packages required."""
import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import shlex
import socket
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
TIME = re.compile(r'^Tempo \(segundos\) = ([0-9.eE+-]+)$', re.M)
CHECKSUM = re.compile(r'^Checksum = ([0-9.eE+-]+)$', re.M)


def positive_list(text):
    try:
        values = [int(x) for x in text.split(',')]
        if not values or any(x < 1 for x in values) or len(set(values)) != len(values):
            raise ValueError
        return sorted(values)
    except ValueError:
        raise argparse.ArgumentTypeError('informe inteiros positivos distintos separados por vírgulas')


def capture(command):
    try:
        p = subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=15)
        return p.stdout.strip() if p.returncode == 0 else f'indisponível: {p.stdout.strip()}'
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f'indisponível: {exc}'


def compare_files(a, b, n):
    expected = n * n * 8
    if a.stat().st_size != expected or b.stat().st_size != expected:
        raise ValueError('tamanho inesperado de arquivo de matriz')
    with a.open('rb') as left, b.open('rb') as right:
        offset = 0
        while block := left.read(8 * 8192):
            other = right.read(len(block))
            for i, (x, y) in enumerate(zip(struct.iter_unpack('=d', block), struct.iter_unpack('=d', other))):
                if not math.isfinite(x[0]) or not math.isfinite(y[0]) or not math.isclose(x[0], y[0], rel_tol=1e-12, abs_tol=1e-9):
                    raise ValueError(f'resultado divergente no elemento {offset + i}: {x[0]} != {y[0]}')
            offset += len(block) // 8


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output', required=True, type=Path, help='diretório novo para resultados')
    ap.add_argument('--sizes', type=positive_list, default=positive_list('256,512,1024'))
    ap.add_argument('--processes', type=positive_list, default=positive_list('1,2,4,8'))
    ap.add_argument('--nodes', type=positive_list, default=positive_list('1,2'))
    ap.add_argument('--repetitions', type=int, default=5)
    ap.add_argument('--seed', type=int, default=2026)
    ap.add_argument('--launcher', choices=['local', 'slurm'], default='slurm')
    ap.add_argument('--srun-options', default='', help='opções extras do srun, por exemplo --mpi=pmix')
    ap.add_argument('--mpirun-options', default='', help='opções extras do mpirun local')
    args = ap.parse_args()
    if args.repetitions < 5:
        ap.error('são necessárias pelo menos cinco repetições')
    if args.launcher == 'local' and args.nodes != [1]:
        ap.error('o modo local suporta apenas --nodes 1')
    if args.launcher == 'slurm' and not os.environ.get('SLURM_JOB_ID'):
        ap.error('o modo slurm deve ser executado dentro de uma alocação Slurm')
    allocated = int(os.environ.get('SLURM_JOB_NUM_NODES', '0'))
    if args.launcher == 'slurm' and max(args.nodes) > allocated:
        ap.error('a quantidade de nodos solicitada excede a alocação')
    configs = [(n, nodes, p) for n in args.sizes for nodes in args.nodes for p in args.processes if p >= nodes]
    if any(not any(c[1] == nodes for c in configs) for nodes in args.nodes):
        ap.error('cada número de nodos precisa de pelo menos tantos processos quanto nodos')
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    logs = output / 'logs'
    logs.mkdir()
    programs = {'seq': ROOT / 'build/matmul_seq', 'mpi': ROOT / 'build/matmul_mpi',
                'mpi_optimized': ROOT / 'build/matmul_mpi_optimized'}
    if not all(path.is_file() for path in programs.values()):
        raise ValueError('compile primeiro com make')
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    hosts = []
    if args.launcher == 'slurm':
        result = subprocess.run(['scontrol', 'show', 'hostnames', os.environ['SLURM_JOB_NODELIST']],
                                text=True, capture_output=True, check=True)
        hosts = result.stdout.splitlines()
        if len(hosts) < max(args.nodes):
            raise ValueError('não foi possível identificar os nodos da alocação')
    metadata = {
        'allocated_hosts': hosts,
        'created_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
        'arguments': vars(args) | {'output': str(output)},
        'versions_tested': list(programs),
        'hostname': socket.gethostname(),
        'slurm': {k: v for k, v in os.environ.items() if k.startswith('SLURM_')},
        'mpi_environment': {k: v for k, v in os.environ.items() if k.startswith(('OMPI_MCA_', 'PMIX_MCA_'))},
        'thread_environment': {'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1'},
        'versions': {'gcc': capture(['gcc', '--version']), 'mpicc': capture(['mpicc', '--version']),
                     'mpi': capture(['mpirun', '--version']), 'lscpu': capture(['lscpu']),
                     'build_recipe': capture(['make', '-n', '-B', 'all'])},
        'sha256': {str(p.relative_to(ROOT)): sha(p) for p in
                   [ROOT / 'matmul_seq.c', ROOT / 'matmul_mpi.c', ROOT / 'matmul_mpi_optimized.c',
                    *programs.values(), ROOT / 'Makefile', Path(__file__), ROOT / 'experiments/slurm.sh',
                    ROOT / 'experiments/analyze.py', ROOT / 'experiments/plot.R']},
    }
    if hosts:
        metadata['node_lscpu'] = {host: capture(['srun', '--nodes=1', '--ntasks=1',
                                               '--nodelist=' + host, 'lscpu']) for host in hosts}
    (output / 'metadata.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + '\n')
    env = os.environ.copy()
    env.update(OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
    srun_extra, mpirun_extra = shlex.split(args.srun_options), shlex.split(args.mpirun_options)
    def launch(version, n, nodes, processes, matrix=None):
        program = programs[version]
        prefix = (['srun', '--nodes', str(nodes), '--ntasks', str(processes), '--cpus-per-task=1',
                   '--distribution=block', '--cpu-bind=verbose,cores', '--nodelist=' + ','.join(hosts[:nodes])] + srun_extra if args.launcher == 'slurm'
                  else ([] if version == 'seq' else ['mpirun', '-np', str(processes)] + mpirun_extra))
        cmd = prefix + [str(program), str(n)] + ([str(matrix)] if matrix else [])
        return cmd
    counter = 0
    def execute(cmd, label):
        nonlocal counter
        counter += 1
        print(f'[{counter}] {label}: {shlex.join(cmd)}', flush=True)
        proc = subprocess.run(cmd, cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        (logs / f'{counter:05d}.txt').write_text('$ ' + shlex.join(cmd) + '\n\nSTDOUT:\n' + proc.stdout + '\nSTDERR:\n' + proc.stderr)
        if proc.returncode:
            raise RuntimeError(f'comando falhou (código {proc.returncode}); consulte {logs / f"{counter:05d}.txt"}')
        t, checksum = TIME.search(proc.stdout), CHECKSUM.search(proc.stdout)
        if not t or not checksum:
            raise ValueError(f'saída inesperada em {logs / f"{counter:05d}.txt"}')
        value, check = float(t.group(1)), float(checksum.group(1))
        if not math.isfinite(value) or value <= 0 or not math.isfinite(check):
            raise ValueError('tempo ou checksum inválido')
        return value, check
    # Verify each size and placement before collecting timings; do not include validation runs in CSV.
    checksums = {}
    with tempfile.TemporaryDirectory(prefix='matmul-verify-') as tmp:
        tmp = Path(tmp)
        for n in args.sizes:
            a, b = tmp / 'seq.bin', tmp / 'mpi.bin'
            _, checksums[n] = execute(launch('seq', n, 1, 1, a), f'validação seq N={n}')
            for _, nodes, p in (x for x in configs if x[0] == n):
                for version in ('mpi', 'mpi_optimized'):
                    _, check = execute(launch(version, n, nodes, p, b), f'validação {version} N={n}, nodos={nodes}, p={p}')
                    compare_files(a, b, n)
                    if not math.isclose(check, checksums[n], rel_tol=1e-12, abs_tol=1e-9):
                        raise ValueError('checksum de validação divergente')
    fields = ['timestamp_utc', 'version', 'n', 'nodes', 'processes', 'repetition', 'seconds', 'checksum', 'log']
    with (output / 'raw.csv').open('x', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for rep in range(1, args.repetitions + 1):
            jobs = [('seq', n, 1, 1) for n in args.sizes] + [(v, *c) for v in ('mpi', 'mpi_optimized') for c in configs]
            random.Random(args.seed + rep).shuffle(jobs)
            for version, n, nodes, p in jobs:
                seconds, check = execute(launch(version, n, nodes, p), f'repetição {rep}: {version} N={n}, nodos={nodes}, p={p}')
                if not math.isclose(check, checksums[n], rel_tol=1e-12, abs_tol=1e-9):
                    raise ValueError(f'checksum divergente em {logs / f"{counter:05d}.txt"}')
                writer.writerow(dict(timestamp_utc=dt.datetime.now(dt.timezone.utc).isoformat(), version=version,
                                     n=n, nodes=nodes, processes=p, repetition=rep, seconds=seconds,
                                     checksum=check, log=f'logs/{counter:05d}.txt'))
                f.flush()
    (output / 'COMPLETE').write_text('Coleta concluída com sucesso.\n')
    print(f'Coleta concluída: {output}')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f'Erro: {exc}')
