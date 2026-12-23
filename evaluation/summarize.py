#!/usr/bin/env python3
"""Summarize REAL recorded Mech Royale placements. Not a game simulator."""
import argparse
import csv
import math
import statistics
from collections import defaultdict


def load_results(path):
    groups = defaultdict(list)
    seeds = defaultdict(dict)
    with open(path, newline='', encoding='utf-8-sig') as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames or not {'version', 'place'}.issubset(reader.fieldnames):
            raise ValueError('CSV must contain version,place columns (optional seed column)')
        for line_num, row in enumerate(reader, 2):
            version = (row.get('version') or '').strip()
            place_text = (row.get('place') or '').strip()
            if not version and not place_text:
                continue
            if not version or not place_text:
                raise ValueError(f'Line {line_num}: version and place both required')
            try:
                place = int(place_text)
            except ValueError as exc:
                raise ValueError(f'Line {line_num}: place must be an integer') from exc
            if not 1 <= place <= 16:
                raise ValueError(f'Line {line_num}: place must be 1 through 16')
            groups[version].append(place)
            seed = (row.get('seed') or '').strip()
            if seed:
                if seed in seeds[version]:
                    raise ValueError(f'Line {line_num}: duplicate seed {seed!r} for {version!r}')
                seeds[version][seed] = place
    return groups, seeds


def metrics(places):
    points = [16 - p for p in places]
    n = len(points)
    avg = statistics.mean(points)
    sd = statistics.stdev(points) if n > 1 else 0.0
    ci = 1.96 * sd / math.sqrt(n) if n > 1 else None
    return {'n': n, 'mean_place': statistics.mean(places), 'points': avg,
            'wins': sum(p == 1 for p in places), 'top4': sum(p <= 4 for p in places),
            'ci': ci}


def summarize(path, compare=None):
    groups, seeds = load_results(path)
    if not groups:
        print('No results yet. Add REAL match outcomes to the CSV; no scores are simulated.')
        return
    print('VERSION           N  MEAN PLACE  POINTS/MATCH  95% CI HALF-WIDTH  WINS  TOP4')
    print('-' * 80)
    for version in sorted(groups):
        m = metrics(groups[version])
        ci = f"±{m['ci']:.2f}" if m['ci'] is not None else 'n/a'
        print(f"{version[:16]:16} {m['n']:3}  {m['mean_place']:10.2f}  "
              f"{m['points']:12.2f}  {ci:>17}  {m['wins']:4}  {m['top4']:4}")
    print('\n95% CI is a normal approximation and assumes independent, representative matches.')
    if compare:
        left, right = compare
        if left not in groups or right not in groups:
            raise ValueError('Both comparison versions must appear in the CSV')
        shared = sorted(set(seeds[left]) & set(seeds[right]))
        if not shared:
            print(f'No matching seed labels for {left} vs {right}; cannot do paired comparison.')
        else:
            diffs = [(16 - seeds[right][s]) - (16 - seeds[left][s]) for s in shared]
            delta = statistics.mean(diffs)
            print(f'Paired comparison: {right} minus {left}; {len(shared)} shared seeds; '
                  f'average points change {delta:+.3f}')
            print('Only treat seeds as paired when both versions actually faced comparable conditions.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', help='Real recorded results with version,place and optional seed')
    parser.add_argument('--compare', nargs=2, metavar=('BASELINE', 'CANDIDATE'))
    args = parser.parse_args()
    summarize(args.csv, args.compare)


if __name__ == '__main__':
    main()
