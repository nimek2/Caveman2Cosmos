"""Summarize detailed AI diagnostics separately from uninstrumented timing.

Host Python 3. Native scopes are nested: their inclusive times must not be
added. Caller/role/actor tables locate work rather than establish causation.
"""
import argparse
import json
import re
import statistics
from pathlib import Path


def summarize(path, first_turn):
    kinds = ('SCOPE', 'COUNT', 'ROLE', 'PATH_CALLER', 'ACTOR_SCOPE',
             'ACTOR_CALLER', 'ACTOR_COUNT', 'UNIT')
    rows = {kind: [] for kind in kinds}
    for line in path.read_text(errors='replace').splitlines():
        match = re.search(r'AI_PERF_(\w+) ', line)
        if not match or match[1] not in rows:
            continue
        row = dict(re.findall(r'(\w+)=([^\s]+)', line))
        if int(row['turn']) >= first_turn:
            rows[match[1]].append(row)
    complete = {int(row['turn']) for row in rows['COUNT']
                if row['counter'] == 'WORKER_MISSION_FAILURES'}
    result = {'completeTurns': sorted(complete)}
    for kind in kinds:
        groups = {}
        for row in rows[kind]:
            if int(row['turn']) not in complete:
                continue
            keys = [key for key in ('map', 'player', 'scope', 'caller',
                                    'counter', 'unitAI', 'unit') if key in row]
            label = '/'.join(key + '=' + row[key] for key in keys)
            group = groups.setdefault(label, {})
            for key, value in row.items():
                if key in keys or key in ('turn', 'variant'):
                    continue
                group.setdefault(key, []).append(float(value))
        medians = {name: {key: statistics.median(values)
                         for key, values in group.items()}
                   for name, group in groups.items()}
        metric = 'pathMs' if 'CALLER' in kind else 'decisionMs' if kind in ('ROLE', 'UNIT') else 'totalMs' if 'SCOPE' in kind else 'value'
        result[kind] = dict(sorted(medians.items(),
                                  key=lambda item: -item[1].get(metric, 0)))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('logs', nargs='+', type=Path)
    parser.add_argument('--first-turn', type=int, default=744)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = {str(path): summarize(path, args.first_turn) for path in args.logs}
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    for name, data in result.items():
        print(name, data['completeTurns'])
        for kind in ('SCOPE', 'PATH_CALLER', 'ROLE', 'UNIT'):
            print(kind, json.dumps(dict(list(data[kind].items())[:12]), indent=2))
