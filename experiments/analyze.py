#!/usr/bin/env python3
"""Summarize a complete collection and bootstrap speedup uncertainty."""
import argparse
import csv
import json
import math
from pathlib import Path
import random
import statistics
import sys


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('directory', type=Path)
    ap.add_argument('--bootstrap', type=int, default=5000)
    ap.add_argument('--seed', type=int, default=2026)
    args = ap.parse_args()
    directory = args.directory
    if not (directory / 'COMPLETE').is_file():
        raise ValueError('coleta incompleta: arquivo COMPLETE ausente')
    if args.bootstrap < 1000:
        raise ValueError('use pelo menos 1000 amostras bootstrap')
    config = json.loads((directory / 'metadata.json').read_text())['arguments']
    groups = {}
    with (directory / 'raw.csv').open(newline='') as f:
        for row in csv.DictReader(f):
            key = (row['version'], int(row['n']), int(row['nodes']), int(row['processes']))
            rep, value = int(row['repetition']), float(row['seconds'])
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f'tempo inválido: {row}')
            if rep in groups.setdefault(key, {}):
                raise ValueError(f'repetição duplicada: {key}, {rep}')
            groups[key][rep] = value
    expected = {('seq', n, 1, 1) for n in config['sizes']}
    expected |= {('mpi', n, node, p) for n in config['sizes'] for node in config['nodes']
                 for p in config['processes'] if p >= node}
    if set(groups) != expected or any(set(g) != set(range(1, config['repetitions'] + 1)) for g in groups.values()):
        raise ValueError('configurações ou repetições ausentes/inesperadas em raw.csv')
    rng = random.Random(args.seed)
    fields = ['version', 'n', 'nodes', 'processes', 'samples', 'mean_seconds', 'sd_seconds',
              'speedup', 'speedup_ci_low', 'speedup_ci_high']
    with (directory / 'summary.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for (version, n, nodes, p), by_rep in sorted(groups.items(), key=lambda x: (x[0][1], x[0][0], x[0][2], x[0][3])):
            values = list(by_rep.values())
            row = dict(version=version, n=n, nodes=nodes, processes=p, samples=len(values),
                       mean_seconds=statistics.mean(values), sd_seconds=statistics.stdev(values),
                       speedup='', speedup_ci_low='', speedup_ci_high='')
            if version == 'mpi':
                baseline = list(groups[('seq', n, 1, 1)].values())
                ratios = sorted(statistics.mean(rng.choices(baseline, k=len(baseline))) /
                                statistics.mean(rng.choices(values, k=len(values))) for _ in range(args.bootstrap))
                row.update(speedup=statistics.mean(baseline) / statistics.mean(values),
                           speedup_ci_low=ratios[int(0.025 * (args.bootstrap - 1))],
                           speedup_ci_high=ratios[int(0.975 * (args.bootstrap - 1))])
            writer.writerow(row)
    (directory / 'analysis.json').write_text(json.dumps({'bootstrap_samples': args.bootstrap, 'seed': args.seed,
         'method': 'percentile bootstrap; independent resampling of sequential and MPI times'}, indent=2) + '\n')
    print(f'Resumo: {directory / "summary.csv"}')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(f'Erro: {exc}')
