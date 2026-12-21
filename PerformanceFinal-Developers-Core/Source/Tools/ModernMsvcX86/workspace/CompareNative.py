"""Validate the two native MSVC 19.44 runs and extend the Snofru table."""

import argparse
import hashlib
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
AUDIT = HERE.parent / 'PerformanceFinalAudit_2026-11-10'
from UpdateTimingTable import END, START, native, read_json, table_row

FORUM = HERE.parent / 'PerformanceFinalForum_2026-11-10'


def read_text(path):
    return path.read_text(encoding='utf-8-sig')


def boundary_rows(run):
    rows = [line.split('\t') for line in read_text(run / 'timing-state.tsv').splitlines()]
    if [int(row[0]) for row in rows] != list(range(START, END + 1)):
        raise ValueError(f'Expected all {END - START + 1} boundaries in {run}')
    return rows


def compare_states(left_run, right_run, left, right):
    pairs = list(zip(boundary_rows(left_run), boundary_rows(right_run)))
    result = {}
    for key, extract in {
        'state': lambda row: row[3:],
        'mapRng': lambda row: row[1],
        'gameRng': lambda row: row[2],
        'observedStateAndRng': lambda row: row[1:],
    }.items():
        changes = [int(a[0]) for a, b in pairs if extract(a) != extract(b)]
        result[key] = {
            'firstDifferentTurn': changes[0] if changes else None,
            'matchingBoundaries': len(pairs) - len(changes),
            'finalMatches': not changes or changes[-1] != END,
        }
    for name in ('city-events.tsv', 'combat-events.tsv'):
        def events(run):
            path = run / name
            lines = read_text(path).splitlines() if path.is_file() else []
            return lines[1:] if name == 'city-events.tsv' else lines
        before, after = [events(run) for run in (left_run, right_run)]
        result[name] = {'matches': before == after, 'leftCount': len(before), 'rightCount': len(after)}
    snapshots = {}
    for turn in (START, END):
        files = [run / f'decision-state-T{turn}.txt' for run in (left_run, right_run)]
        if all(path.is_file() and path.stat().st_size for path in files):
            first, second = [file_hash(path) for path in files]
            snapshots[str(turn)] = {'leftSha256': first, 'rightSha256': second, 'matches': first == second}
    if snapshots:
        result['detailedCityUnitAndGroupState'] = snapshots

    last_matching = (result['observedStateAndRng']['firstDifferentTurn'] or (END + 1)) - 1
    if last_matching > START:
        before, after = [sum(run['secondsByTurn'][turn] for turn in range(START, last_matching))
                         for run in (left, right)]
        result['matchingPrefix'] = {
            'turns': last_matching - START, 'endBoundary': last_matching,
            'leftSeconds': before, 'rightSeconds': after,
            'wallTimeChangePercent': change(before, after),
        }
    return result


def change(before, after):
    return 100 * (after / before - 1)


def file_hash(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest().upper()


def verify_pair(lto_run, pgo_run, lto, pgo):
    for label, directory, metrics in [('lto', lto_run, lto), ('pgo', pgo_run, pgo)]:
        variant = HERE / 'variants' / label
        build = read_json(directory / 'experimental-build.json')
        if build['dllSha256'] != metrics['dll'] or file_hash(variant / 'CvGameCoreDLL.dll') != metrics['dll']:
            raise ValueError(f'The run does not match the measured {label} build')
    if lto['dll'] == pgo['dll']:
        raise ValueError('The tested DLLs must differ')
    for name in ('source-assets-settings.json', 'environment-flags.json', 'all-benchmark-flags.json'):
        if read_json(lto_run / name) != read_json(pgo_run / name):
            raise ValueError(f'Inputs differ in {name}')
    if read_text(lto_run / 'all-options.tsv') != read_text(pgo_run / 'all-options.tsv'):
        raise ValueError('Game options differ')
    hooks = [read_text(run / 'benchmark-hook.py').replace(str(run.resolve()), '<run>') for run in (lto_run, pgo_run)]
    if hooks[0] != hooks[1]:
        raise ValueError('Timing hooks differ')
    before, after = [read_text(HERE / 'variants' / variant / 'build.bff') for variant in ('lto', 'pgo')]
    stripped, count = re.subn(r' /LIBPATH:"[^\n"]+" /USEPROFILE:PGD="[^\n"]+"', '', after)
    if count != 1 or stripped != before:
        raise ValueError('Expected only the PGO linker options to change between measured builds')


def state_description(result):
    def field(key):
        turn = result[key]['firstDifferentTurn']
        return f'first differed at T{turn}' if turn is not None else 'matched at all 121 boundaries'
    text = f"Observed game state {field('state')}, map RNG {field('mapRng')}, and game RNG {field('gameRng')}."
    text += ' City events ' + ('matched' if result['city-events.tsv']['matches'] else 'differed')
    text += ' and combat events ' + ('matched.' if result['combat-events.tsv']['matches'] else 'differed.')
    prefix = result.get('matchingPrefix')
    if prefix and prefix['turns'] < END - START:
        text += (f" Wall time changed {prefix['wallTimeChangePercent']:+.2f}% over the first {prefix['turns']} turns"
                 ' with matching observed state and RNG.')
    return text


def replace_file(path, content):
    temp = path.with_suffix(path.suffix + '.new')
    temp.write_text(content, encoding='utf-8')
    temp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lto', type=Path, required=True)
    parser.add_argument('--pgo', type=Path, required=True)
    parser.add_argument('--training', type=Path, required=True)
    parser.add_argument('--legacy', type=Path, default=AUDIT / 'final-120/runs/performance-final-x86-lto-120-retry1')
    parser.add_argument('--table', type=Path, default=FORUM / 'ComparisonWithX64.md')
    parser.add_argument('--write-table', action='store_true')
    args = parser.parse_args()
    lto_run, pgo_run, train_run = (path.resolve() for path in (args.lto, args.pgo, args.training))
    lto, pgo = [native(run) for run in (lto_run, pgo_run)]
    verify_pair(lto_run, pgo_run, lto, pgo)
    legacy_run = args.legacy.resolve()
    legacy = native(legacy_run)
    pairs = {
        'modernLtoVsPgo': (lto_run, pgo_run, lto, pgo),
        'legacyLtoVsModernLto': (legacy_run, lto_run, legacy, lto),
        'legacyLtoVsModernPgo': (legacy_run, pgo_run, legacy, pgo),
    }
    comparisons = {
        label: {**compare_states(a, b, left, right),
                'wallTimeChangePercent': change(left['total'], right['total']),
                'processCpuChangePercent': change(left['timedProcessCpuSeconds'], right['timedProcessCpuSeconds'])}
        for label, (a, b, left, right) in pairs.items()
    }
    train = read_json(train_run / 'manifest.json')
    capture = HERE / 'profile/CvGameCoreDLL!1.pgc'
    if (train['startTurn'] != START or train['endTurn'] <= START or train['saveSha256'] != lto['save']
            or train['dllSha256'] != file_hash(HERE / 'variants/train/CvGameCoreDLL.dll')
            or not capture.is_file() or not capture.stat().st_size):
        raise ValueError('Missing verified training run or profile capture')
    data = {
        'compiler': 'MSVC 19.44.35230 x86 with the VC 7.1 STL ABI',
        'lto': {'run': str(lto_run), **lto}, 'pgo': {'run': str(pgo_run), **pgo},
        'training': {'run': str(train_run), 'turns': train['endTurn'] - START, 'pgcSha256': file_hash(capture)},
        'comparisons': comparisons,
    }
    labels = [('Performance Final x86 MSVC 19.44 (LTO ON, Stack Promotions off)', lto),
              ('Performance Final x86 MSVC 19.44 (LTO + PGO, Stack Promotions off)', pgo)]
    rows = [table_row(label, metrics) for label, metrics in labels]
    comparison = comparisons['modernLtoVsPgo']
    snapshots = comparison.get('detailedCityUnitAndGroupState', {})
    if set(snapshots) != {str(START), str(END)}:
        raise ValueError('Missing detailed initial or final city, unit and group state')
    details = ', '.join(f"T{turn} {'matched' if state['matches'] else 'differed'}"
                        for turn, state in snapshots.items())
    note = (f"The MSVC 19.44 x86 runs use the original Civ4 engine and the VC 7.1 STL ABI. "
            f"Both used `/O2 /GL /LTCG` and the same compatibility source. PGO trained on "
            f"{data['training']['turns']} turns from the same save, then measured all 120 from T742 again. "
            f"PGO changed wall time by {comparison['wallTimeChangePercent']:+.2f}% and process CPU time by "
            f"{comparison['processCpuChangePercent']:+.2f}%. {state_description(comparison)} "
            f"Detailed city, unit and group snapshots showed {details}. "
            'The comparison data also include the VC 7.1 LTO reference. '
            f'[Build and run data](../{HERE.name}/comparison.json)')
    replace_file(HERE / 'comparison.json', json.dumps(data, indent=2) + '\n')
    if args.write_table:
        report = args.table.resolve()
        lines = [line for line in read_text(report).splitlines()
                 if not line.startswith('The MSVC 19.44 x86 runs use ')
                 and not any(line.startswith(f'| {label} |') for label, _ in labels)]
        index = max(index for index, line in enumerate(lines) if line.startswith('|')) + 1
        lines[index:index] = rows
        replace_file(report, '\n'.join(lines).rstrip() + '\n\n' + note + '\n')
    print('\n'.join(rows))
    print(note)


if __name__ == '__main__':
    main()
