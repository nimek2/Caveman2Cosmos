"""Add the verified, merged Snofru runs to the historical comparison."""

import argparse
import csv
import json
import math
import statistics
from pathlib import Path


HERE = Path(__file__).resolve().parent
AUDIT = HERE.parent
FORUM = AUDIT.parent / 'PerformanceFinalForum_2026-11-10'
START, END = 742, 862
SAVE = '0744E0047E5D7DB0493DBFAA3058F2EC78F9D32160B24C3AA1991E4AFE887226'
X86 = '0b101470995a30d0fa93a6811706382fdc83a943'
X64 = 'd2c19c739e6042c93f81572e694b1df0b55e3969'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def read_rows(path, delimiter=','):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream, delimiter=delimiter))


def verify_stack_off(run):
    witness = (run / 'stack-promotions.tsv').read_text(encoding='utf-8-sig').splitlines()
    if witness != [f'{turn}\t0' for turn in range(START, END + 1)]:
        raise ValueError(f'Stack Promotions OFF is unverified across the full window in {run}')


def metrics(run, turn_rows, durations, memory_file, memory_field):
    if [(int(row['fromTurn']), int(row['boundary'])) for row in turn_rows] != [
        (turn, turn + 1) for turn in range(START, END)
    ] or not all(math.isfinite(value) and value > 0 for value in durations):
        raise ValueError(f'Missing or invalid turn intervals in {run}')
    verify_stack_off(run)
    memory = [row for row in read_rows(run / memory_file, '\t')
              if START <= int(row[memory_field]) < END]
    if not memory:
        raise ValueError(f'Missing timed memory samples in {run}')
    clocks = [float(row['actualMHz']) for row in read_rows(run / 'cpu-frequency.tsv', '\t')
              if START <= int(row['turn']) < END and row['actualMHz'] and row['busyPct']
              and float(row['busyPct']) >= 25]
    return {
        'turns': len(durations), 'total': sum(durations), 'average': statistics.mean(durations),
        'median': statistics.median(durations), 'p95': sorted(durations)[math.ceil(0.95 * len(durations)) - 1],
        'peak': max(durations), 'peakTurn': START + durations.index(max(durations)),
        'over30': sum(value >= 30 for value in durations),
        'peakPrivateMiB': max(int(row['privateBytes']) for row in memory) / 2**20,
        'peakWorkingSetMiB': max(int(row['workingSetBytes']) for row in memory) / 2**20,
        'medianBusyCpuMHz': statistics.median(clocks) if clocks else None,
        'secondsByTurn': dict(zip(range(START, END), durations)),
    }


def native(run):
    manifest = read_json(run / 'manifest.json')
    integrity = read_json(run / 'input-integrity.json')
    restored = read_json(run / 'installation-integrity.json')
    if (manifest['sourceCommit'] != X86 or manifest['saveSha256'] != SAVE
            or (manifest['startTurn'], manifest['endTurn']) != (START, END)
            or not manifest['fullDllRecalculation'] or not manifest['timingClaim']
            or not manifest['autosaveDisabledInDLL'] or (run / 'benchmark-error.json').exists()
            or integrity['before'] != SAVE or integrity['after'] != SAVE
            or not restored or not all(row['matches'] for row in restored)):
        raise ValueError('Native x86 manifest or restoration did not verify')
    rows = read_rows(run / 'native-turn-times.csv')
    events = [row for row in read_rows(run / 'city-events.tsv', '\t')
              if row['autoRaze'] is not None and START <= int(row['turn']) <= END]
    return {
        **metrics(run, rows, [float(row['seconds']) for row in rows], 'memory-samples.tsv', 'turn'),
        'commit': X86, 'save': SAVE, 'dll': manifest['dllSha256'],
        'timedProcessCpuSeconds': sum(float(row['cpuSeconds']) for row in rows),
        'founded': sum(row['event'] == 'BUILT' for row in events),
        'conquered': sum(row['event'] == 'ACQUIRED' and row['conquest'] == '1' for row in events),
    }


def openciv4(run, source_commit=X64):
    manifest = read_json(run / 'run.json')
    build = manifest['build']
    replay = read_json(run / 'city-replay-summary.json')
    if (build['sourceCommit'] != source_commit or build['saveSha256'] != SAVE or replay['inputSha256'] != SAVE
            or (manifest['startTurn'], manifest['endTurn'], manifest['turns']) != (START, END, END - START)
            or manifest['exitCode'] != 0 or not manifest['fullDllRecalculation']
            or not manifest['nativeAutosavesDisabled'] or not manifest['stackPromotionsOffVerified']
            or manifest['loadedDllSha256'] != build['dllSha256']
            or manifest['inputAfterSha256'] != SAVE or manifest['copiedInputAfterSha256'] != SAVE
            or not manifest['restoredRuntime'] or not all(manifest['restoredRuntime'].values())
            or not manifest['restoredSettings'] or not all(manifest['restoredSettings'].values())):
        raise ValueError('OpenCiv4 x64 manifest or restoration did not verify')
    rows = read_rows(run / 'engine-turn-times.csv')
    return {
        **metrics(run, rows, [int(row['wallMilliseconds']) / 1000 for row in rows],
                  'process-samples.tsv', 'boundary'),
        'commit': source_commit, 'save': SAVE, 'dll': build['dllSha256'],
        'timedGameThreadCpuSeconds': manifest.get('engineGameThreadCpuSeconds'),
        'founded': replay['founded'], 'conquered': replay['conquestEvents'],
    }


def duration(seconds):
    hours, remainder = divmod(round(seconds * 1000), 3600000)
    minutes, remainder = divmod(remainder, 60000)
    return f'{hours}:{minutes:02d}:{remainder / 1000:06.3f}'


def table_row(label, row):
    return (f"| {label} | {row['turns']} | {duration(row['total'])} | {row['average']:.2f} s | "
            f"{row['p95']:.2f} s | {row['peak']:.2f} s ({row['peakTurn']}) | {row['over30']} | "
            f"{row['founded']} | {row['conquered']} | {row['peakPrivateMiB']:.1f} | {row['peakWorkingSetMiB']:.1f} |")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--x86', type=Path, default=HERE / 'runs/performance-final-x86-120')
    parser.add_argument('--x64', type=Path,
                        default=AUDIT / 'phase3/x64-comparison/snofru-final-x64-stack-off-120')
    args = parser.parse_args()
    after_x86, after_x64 = native(args.x86), openciv4(args.x64)
    before = read_json(FORUM / 'benchmark-comparison-with-x64.json')
    report = FORUM / 'ComparisonWithX64.md'
    original = report.read_text(encoding='utf-8')
    anchor = next(line for line in original.splitlines() if line.startswith('| Latest Performance x64 (OpenCiv4) |'))
    rows = [table_row(f'Performance Final x86 `{X86[:9]}` (Stack Promotions off)', after_x86),
            table_row(f'Performance x64 `{X64[:9]}` (Stack Promotions off)', after_x64)]
    lines = original.splitlines()
    for commit, expected_row in zip((X86, X64), rows):
        existing = [line for line in lines if f'`{commit[:9]}` (Stack Promotions off)' in line]
        if len(existing) > 1 or (existing and existing[0] != expected_row):
            raise ValueError('A final row differs from its verified result')
        if existing:
            lines.remove(existing[0])
    original = '\n'.join(lines) + '\n'
    notes = ('\nThe two final rows include the merge from master `8d078b64d` and use the same original T742 save. '
             'Both verified Stack Promotions off through T862. The x86 run recovered the historical BUG INIs. '
             'The x64 run recorded the current branch settings because the old x64 run did not retain their hashes. '
             'The merges also change gameplay and assets, so differences compare the full builds. '
             '[Final run data](../PerformanceFinalAudit_2026-11-10/final-120/comparison.json)\n')
    output = original.replace(anchor, '\n'.join([anchor, *rows]), 1).rstrip() + '\n' + notes
    result = {
        'master': '8d078b64db5b0eb27c69ddf607827e9994bffd1d', 'saveSha256': SAVE,
        'startTurn': START, 'endBoundary': END, 'before': before,
        'after': {'performanceFinal': after_x86, 'performanceX64': after_x64},
        'runs': {'x86': str(args.x86.resolve()), 'x64': str(args.x64.resolve())},
        'relativeToHistoricalMaster': {
            name: {'baselineCommit': before['master']['commit'],
                   'speedRatio': before['master']['total'] / row['total'],
                   'timeReductionPercent': 100 * (1 - row['total'] / before['master']['total']),
                   'throughputIncreasePercent': 100 * (before['master']['total'] / row['total'] - 1)}
            for name, row in [('performanceFinal', after_x86), ('performanceX64', after_x64)]
        },
        'x86RelativeToBeforeFinalOptimizations': {
            'baselineCommit': before['performanceFinal']['commit'],
            'speedRatio': before['performanceFinal']['total'] / after_x86['total'],
            'timeReductionPercent': 100 * (1 - after_x86['total'] / before['performanceFinal']['total']),
        },
    }
    (HERE / 'comparison.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    pending = report.with_suffix('.md.new')
    pending.write_text(output, encoding='utf-8')
    pending.replace(report)
    print('\n'.join(rows))


if __name__ == '__main__':
    main()
