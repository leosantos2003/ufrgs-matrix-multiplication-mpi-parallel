#!/usr/bin/env python3
"""Valida as matrizes e coleta tempos por rank nas versões MPI instrumentadas."""
import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import random
import shlex
import socket
import statistics
import subprocess
import sys
import tempfile
from itertools import combinations

from run import ROOT, TIME, CHECKSUM, capture, compare_files, positive_list

PHASES = ('broadcast', 'scatter', 'compute', 'gather')
VERSIONS = ('mpi', 'mpi_optimized')
POLICIES = ('baseline', 'pinned')


def policy_list(text):
    values = text.split(',')
    if not values or len(set(values)) != len(values) or any(v not in POLICIES for v in values):
        raise argparse.ArgumentTypeError('use baseline,pinned, sem repetições')
    return values


def parse_output(stdout, processes, expected_nodes=None, expected_policy=None):
    time_match, checksum_match = TIME.search(stdout), CHECKSUM.search(stdout)
    if not time_match or not checksum_match:
        raise ValueError('saída sem tempo ou checksum')
    total, checksum = float(time_match.group(1)), float(checksum_match.group(1))
    if not math.isfinite(total) or total <= 0 or not math.isfinite(checksum):
        raise ValueError('tempo ou checksum inválido')
    records = []
    for line in stdout.splitlines():
        if not line.startswith('PHASE '):
            continue
        fields = dict(part.split('=', 1) for part in line.split()[1:])
        if set(fields) != {'rank', 'host', *PHASES, 'total',
                           'cpu_before', 'cpus_before', 'cpu_after', 'cpus_after', 'policy'}:
            raise ValueError('campos de fase inválidos')
        if fields['policy'] not in POLICIES or (expected_policy is not None and fields['policy'] != expected_policy):
            raise ValueError('política aplicada por um rank difere da solicitada')
        record = {'rank': int(fields['rank']), 'host': fields['host']}
        for when in ('before', 'after'):
            cpu = int(fields['cpu_' + when])
            cpus = [int(value) for value in fields['cpus_' + when].split(',')]
            if not cpus or any(value < 0 for value in cpus) or len(set(cpus)) != len(cpus) or cpu not in cpus:
                raise ValueError('CPU observada ou máscara de afinidade inválida')
            record['cpu_' + when] = cpu
            record['cpus_' + when] = cpus
        for key in (*PHASES, 'total'):
            record[key] = float(fields[key])
            if not math.isfinite(record[key]) or record[key] < 0:
                raise ValueError('tempo de fase inválido')
        if sum(record[key] for key in PHASES) > record['total'] + 1e-6:
            raise ValueError('soma das fases de um rank maior que o total local')
        records.append(record)
    if sorted(r['rank'] for r in records) != list(range(processes)):
        raise ValueError('ranks ausentes ou duplicados na saída instrumentada')
    if expected_nodes is not None and len({r['host'] for r in records}) != expected_nodes:
        raise ValueError('número de nodos observado pelos ranks difere do solicitado')
    if abs(max(r['total'] for r in records) - total) > 1e-9:
        raise ValueError('máximo dos tempos locais difere do total MPI impresso')
    return total, checksum, records


def parse_topology(output):
    """Mapear CPU lógica ao par (socket, core) com os dados de lscpu -p."""
    mapping = {}
    for row in csv.reader(line for line in output.splitlines() if line and not line.startswith('#')):
        try:
            if len(row) != 4:
                return {}
            cpu, core, socket_id = map(int, row[:3])
            if cpu in mapping:
                return {}
            mapping[cpu] = (socket_id, core)
        except ValueError:
            return {}
    return mapping


def affinity_report(records, topologies):
    """Sobreposição das máscaras permitidas, não uso simultâneo comprovado."""
    def mapping_for(host):
        if host in topologies:
            return topologies[host]
        matches = [v for k, v in topologies.items() if k.split('.')[0] == host.split('.')[0]]
        return matches[0] if len(matches) == 1 else {}

    result = {'changed_ranks': ','.join(str(r['rank']) for r in records
                                        if set(r['cpus_before']) != set(r['cpus_after']))}
    incomplete = set()
    for when in ('before', 'after'):
        logical, physical = [], []
        for record in records:
            topology = mapping_for(record['host'])
            if any(cpu not in topology for cpu in record['cpus_' + when]):
                incomplete.add(record['host'])
        for a, b in combinations(records, 2):
            if a['host'] != b['host']:
                continue
            cpus_a, cpus_b = set(a['cpus_' + when]), set(b['cpus_' + when])
            prefix = f"{a['host']}:r{a['rank']}-r{b['rank']}"
            overlap = cpus_a & cpus_b
            if overlap:
                logical.append(prefix + '[' + ','.join(map(str, sorted(overlap))) + ']')
            topology = mapping_for(a['host'])
            cores_a = {topology[cpu] for cpu in cpus_a if cpu in topology}
            cores_b = {topology[cpu] for cpu in cpus_b if cpu in topology}
            common = cores_a & cores_b
            if common:
                physical.append(prefix + '[' + ','.join(f'{s}:{c}' for s, c in sorted(common)) + ']')
        result['logical_overlap_' + when] = ';'.join(logical)
        result['physical_overlap_' + when] = ';'.join(physical)
    result['topology_incomplete_hosts'] = ','.join(sorted(incomplete))
    return result


def validate_pinned(records, report):
    if any(len(r['cpus_before']) != 1 or r['cpus_before'] != r['cpus_after'] for r in records):
        raise ValueError('fixação não observada como uma CPU lógica estável nas duas amostras')
    if report['topology_incomplete_hosts']:
        raise ValueError('topologia incompleta: não é possível validar os núcleos físicos')
    if (report['logical_overlap_before'] or report['logical_overlap_after'] or
            report['physical_overlap_before'] or report['physical_overlap_after']):
        raise ValueError('fixação colocou ranks do mesmo nodo no mesmo núcleo físico')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output', required=True, type=Path, help='diretório novo de resultados')
    ap.add_argument('--sizes', type=positive_list, default=positive_list('1024'))
    ap.add_argument('--nodes', type=positive_list, default=positive_list('1,2'))
    ap.add_argument('--processes', type=positive_list, default=positive_list('4,8'))
    ap.add_argument('--policies', type=policy_list, default=policy_list('baseline'),
                    help='baseline e/ou pinned, separados por vírgula')
    ap.add_argument('--repetitions', type=int, default=5)
    ap.add_argument('--seed', type=int, default=2026)
    ap.add_argument('--launcher', choices=('local', 'slurm'), default='slurm')
    ap.add_argument('--srun-options', default='')
    ap.add_argument('--mpirun-options', default='')
    args = ap.parse_args()
    if args.repetitions < 5:
        ap.error('são necessárias pelo menos cinco repetições')
    if args.launcher == 'local' and args.nodes != [1]:
        ap.error('o modo local suporta apenas --nodes 1')
    if args.launcher == 'slurm' and not os.environ.get('SLURM_JOB_ID'):
        ap.error('o modo slurm requer uma alocação Slurm')
    if args.launcher == 'slurm' and max(args.nodes) > int(os.environ.get('SLURM_JOB_NUM_NODES', '0')):
        ap.error('a quantidade de nodos excede a alocação')
    configs = [(n, nodes, p) for n in args.sizes for nodes in args.nodes
               for p in args.processes if p >= nodes]
    if any(not any(c[1] == nodes for c in configs) for nodes in args.nodes):
        ap.error('cada número de nodos precisa de pelo menos tantos processos quanto nodos')
    programs = {'seq': ROOT / 'build/matmul_seq', 'mpi': ROOT / 'build/matmul_mpi_phases',
                'mpi_optimized': ROOT / 'build/matmul_mpi_optimized_phases'}
    if not all(path.is_file() for path in programs.values()):
        raise ValueError('compile primeiro com make all instrumented')
    hosts = []
    if args.launcher == 'slurm':
        hosts = subprocess.run(['scontrol', 'show', 'hostnames', os.environ['SLURM_JOB_NODELIST']],
                               text=True, capture_output=True, check=True).stdout.splitlines()
        if len(hosts) < max(args.nodes):
            raise ValueError('não foi possível identificar os nodos da alocação')
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    logs = output / 'logs'
    logs.mkdir()
    files = [ROOT / 'matmul_seq.c', ROOT / 'matmul_mpi.c', ROOT / 'matmul_mpi_optimized.c',
             ROOT / 'experiments/matmul_mpi_phases.c', ROOT / 'experiments/pin_mpi_cores.h', ROOT / 'experiments/run_phases.py',
             ROOT / 'experiments/run.py', ROOT / 'experiments/slurm_phases.sh', ROOT / 'Makefile',
             ROOT / 'experiments/slurm_affinity.sh',
             *programs.values()]
    metadata = {
        'created_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
        'arguments': vars(args) | {'output': str(output)}, 'allocated_hosts': hosts,
        'hostname': socket.gethostname(),
        'slurm': {k: v for k, v in os.environ.items() if k.startswith('SLURM_')},
        'mpi_environment': {k: v for k, v in os.environ.items() if k.startswith(('OMPI_MCA_', 'PMIX_MCA_'))},
        'thread_environment': {'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1'},
        'versions': {'gcc': capture(['gcc', '--version']), 'mpicc': capture(['mpicc', '--version']),
                     'mpi': capture(['mpirun', '--version']), 'lscpu': capture(['lscpu']),
                     'build_recipe': capture(['make', '-n', '-B', 'instrumented', 'build/matmul_seq'])},
        'sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
    }
    if hosts:
        metadata['node_lscpu'] = {host: capture(['srun', '--nodes=1', '--ntasks=1',
                                               '--nodelist=' + host, 'lscpu']) for host in hosts}
        metadata['node_cpu_topology'] = {host: capture(['srun', '--nodes=1', '--ntasks=1',
            '--nodelist=' + host, 'lscpu', '-p=CPU,CORE,SOCKET,NODE']) for host in hosts}
    else:
        metadata['node_cpu_topology'] = {socket.gethostname(): capture(['lscpu', '-p=CPU,CORE,SOCKET,NODE'])}
    topologies = {host: parse_topology(value) for host, value in metadata['node_cpu_topology'].items()}
    (output / 'metadata.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + '\n')
    env = os.environ.copy()
    env.update(OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
    srun_extra, mpirun_extra = shlex.split(args.srun_options), shlex.split(args.mpirun_options)

    def launch(version, n, nodes, processes, matrix=None):
        prefix = (['srun', '--nodes', str(nodes), '--ntasks', str(processes), '--cpus-per-task=1',
                   '--distribution=block', '--cpu-bind=verbose,cores', '--nodelist=' + ','.join(hosts[:nodes])] + srun_extra
                  if args.launcher == 'slurm' else
                  ([] if version == 'seq' else ['mpirun', '-np', str(processes)] + mpirun_extra))
        return prefix + [str(programs[version]), str(n)] + ([str(matrix)] if matrix else [])

    counter = 0
    def execute(cmd, label, policy=None):
        nonlocal counter
        counter += 1
        logfile = logs / f'{counter:05d}.txt'
        print(f'[{counter}] {label}: {shlex.join(cmd)}', flush=True)
        run_env = env | ({'MATMUL_AFFINITY_POLICY': policy} if policy else {})
        proc = subprocess.run(cmd, cwd=ROOT, env=run_env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        prefix = f'MATMUL_AFFINITY_POLICY={policy} ' if policy else ''
        logfile.write_text('$ ' + prefix + shlex.join(cmd) + '\n\nSTDOUT:\n' + proc.stdout + '\nSTDERR:\n' + proc.stderr)
        if proc.returncode:
            raise RuntimeError(f'comando falhou (código {proc.returncode}); consulte {logfile}')
        return proc.stdout, f'logs/{counter:05d}.txt'

    checksums = {}
    with tempfile.TemporaryDirectory(prefix='matmul-phases-verify-') as tmp:
        a, b = Path(tmp) / 'seq.bin', Path(tmp) / 'mpi.bin'
        for n in args.sizes:
            stdout, _ = execute(launch('seq', n, 1, 1, a), f'validação seq N={n}')
            match = CHECKSUM.search(stdout)
            if not match or not math.isfinite(float(match.group(1))):
                raise ValueError('checksum sequencial inválido')
            checksums[n] = float(match.group(1))
            for _, nodes, p in (c for c in configs if c[0] == n):
                for version in VERSIONS:
                    for policy in args.policies:
                        stdout, _ = execute(launch(version, n, nodes, p, b),
                                            f'validação {version}/{policy} N={n}, nodos={nodes}, p={p}', policy)
                        _, checksum, records = parse_output(stdout, p, nodes if args.launcher == 'slurm' else None, policy)
                        if policy == 'pinned':
                            validate_pinned(records, affinity_report(records, topologies))
                        compare_files(a, b, n)
                        if not math.isclose(checksum, checksums[n], rel_tol=1e-12, abs_tol=1e-9):
                            raise ValueError('checksum de validação divergente')

    keys = ['timestamp_utc', 'version', 'affinity_policy', 'n', 'nodes', 'processes', 'repetition']
    raw_fields = keys + ['rank', 'host', 'cpu_before', 'cpus_before', 'cpu_after', 'cpus_after',
                         *[x + '_seconds' for x in (*PHASES, 'total')], 'checksum', 'log']
    run_fields = keys + ['critical_rank', 'critical_host', 'total_seconds', 'checksum', 'log']
    for phase in PHASES:
        run_fields += [phase + '_mean_seconds', phase + '_max_seconds', phase + '_max_rank',
                       phase + '_critical_seconds']
    all_runs = []
    affinity_fields = keys + ['changed_ranks', 'logical_overlap_before', 'physical_overlap_before',
                              'logical_overlap_after', 'physical_overlap_after', 'topology_incomplete_hosts', 'log']
    with (output / 'raw.csv').open('x', newline='') as raw_file, (output / 'runs.csv').open('x', newline='') as run_file, \
         (output / 'affinity_runs.csv').open('x', newline='') as affinity_file:
        raw_writer, run_writer = csv.DictWriter(raw_file, fieldnames=raw_fields), csv.DictWriter(run_file, fieldnames=run_fields)
        affinity_writer = csv.DictWriter(affinity_file, fieldnames=affinity_fields)
        raw_writer.writeheader()
        run_writer.writeheader()
        affinity_writer.writeheader()
        for rep in range(1, args.repetitions + 1):
            jobs = [(version, policy, *c) for version in VERSIONS for policy in args.policies for c in configs]
            random.Random(args.seed + rep).shuffle(jobs)
            for version, policy, n, nodes, p in jobs:
                stdout, logfile = execute(launch(version, n, nodes, p),
                                          f'repetição {rep}: {version}/{policy} N={n}, nodos={nodes}, p={p}', policy)
                total, checksum, records = parse_output(stdout, p, nodes if args.launcher == 'slurm' else None, policy)
                if not math.isclose(checksum, checksums[n], rel_tol=1e-12, abs_tol=1e-9):
                    raise ValueError(f'checksum divergente em {logfile}')
                report = affinity_report(records, topologies)
                if policy == 'pinned':
                    validate_pinned(records, report)
                common = dict(timestamp_utc=dt.datetime.now(dt.timezone.utc).isoformat(), version=version, affinity_policy=policy,
                              n=n, nodes=nodes, processes=p, repetition=rep)
                critical = max(records, key=lambda r: r['total'])
                run = common | dict(critical_rank=critical['rank'], critical_host=critical['host'],
                                    total_seconds=critical['total'], checksum=checksum, log=logfile)
                for record in records:
                    raw_writer.writerow(common | {'rank': record['rank'], 'host': record['host'],
                        'cpu_before': record['cpu_before'], 'cpus_before': ','.join(map(str, record['cpus_before'])),
                        'cpu_after': record['cpu_after'], 'cpus_after': ','.join(map(str, record['cpus_after'])),
                        **{x + '_seconds': record[x] for x in (*PHASES, 'total')},
                        'checksum': checksum, 'log': logfile})
                for phase in PHASES:
                    maximum = max(records, key=lambda r: r[phase])
                    run.update({phase + '_mean_seconds': statistics.mean(r[phase] for r in records),
                                phase + '_max_seconds': maximum[phase], phase + '_max_rank': maximum['rank'],
                                phase + '_critical_seconds': critical[phase]})
                run_writer.writerow(run)
                affinity_writer.writerow(common | report | {'log': logfile})
                all_runs.append(run)
                raw_file.flush()
                run_file.flush()
                affinity_file.flush()
    fields = ['version', 'affinity_policy', 'n', 'nodes', 'processes', 'samples', 'metric', 'mean_seconds', 'sd_seconds']
    with (output / 'summary.csv').open('x', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for version, policy, n, nodes, p in sorted((v, policy, *c) for v in VERSIONS for policy in args.policies for c in configs):
            group = [r for r in all_runs if (r['version'], r['affinity_policy'], r['n'], r['nodes'], r['processes']) == (version, policy, n, nodes, p)]
            metrics = ['total_seconds'] + [phase + suffix for phase in PHASES
                        for suffix in ('_mean_seconds', '_max_seconds', '_critical_seconds')]
            for metric in metrics:
                values = [r[metric] for r in group]
                writer.writerow(dict(version=version, affinity_policy=policy, n=n, nodes=nodes, processes=p, samples=len(values),
                                     metric=metric, mean_seconds=statistics.mean(values), sd_seconds=statistics.stdev(values)))
    if set(args.policies) == set(POLICIES):
        fields = ['version', 'n', 'nodes', 'processes', 'metric', 'samples', 'baseline_mean_seconds',
                  'baseline_sd_seconds', 'pinned_mean_seconds', 'pinned_sd_seconds', 'baseline_over_pinned']
        with (output / 'affinity_comparison.csv').open('x', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for version, n, nodes, p in sorted((v, *c) for v in VERSIONS for c in configs):
                groups = {policy: [r for r in all_runs if (r['version'], r['affinity_policy'], r['n'], r['nodes'], r['processes'])
                                    == (version, policy, n, nodes, p)] for policy in POLICIES}
                metrics = ('total_seconds', 'distribution_critical_seconds', 'compute_critical_seconds', 'gather_critical_seconds')
                for metric in metrics:
                    def metric_value(row):
                        if metric == 'distribution_critical_seconds':
                            return row['broadcast_critical_seconds'] + row['scatter_critical_seconds']
                        return row[metric]
                    baseline, pinned = ([metric_value(row) for row in groups[policy]] for policy in POLICIES)
                    base_mean, pin_mean = statistics.mean(baseline), statistics.mean(pinned)
                    writer.writerow(dict(version=version, n=n, nodes=nodes, processes=p, metric=metric,
                        samples=len(baseline), baseline_mean_seconds=base_mean, baseline_sd_seconds=statistics.stdev(baseline),
                        pinned_mean_seconds=pin_mean, pinned_sd_seconds=statistics.stdev(pinned),
                        baseline_over_pinned=base_mean / pin_mean if pin_mean > 0 else ''))
    (output / 'COMPLETE').write_text('Validação, coleta e resumo de fases concluídos.\n')
    print(f'Diagnóstico concluído: {output}')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f'Erro: {exc}')
