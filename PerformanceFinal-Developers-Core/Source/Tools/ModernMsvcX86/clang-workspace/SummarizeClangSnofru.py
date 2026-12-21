"""Compare a completed Clang Snofru run and update the historical table."""

import argparse
import hashlib
from itertools import zip_longest
import json
from pathlib import Path
import sys


lab = Path(__file__).resolve().parent
build = lab.parent
archive = build / 'PagerSnofru120'
reference_lto = archive / 'runs/lto-120'
reference_pgo = archive / 'runs/pgo-120'
table = build / 'PerformanceFinalForum_2026-11-10/ComparisonWithX64.md'
sys.dont_write_bytecode = True
sys.path.insert(0, str(build / 'MinimalAIDrawing'))
from SummarizeAdaptiveOpening import json_file, summarize


def read_state(run):
    return [line.split('\t', 3) for line in (run / 'timing-state.tsv').read_text().splitlines()]


def compare_state(run, reference_run, start, end):
    observed = read_state(run)
    reference = read_state(reference_run)[:len(observed)]
    expected = list(range(start, end + 1))
    assert [int(row[0]) for row in observed] == expected
    assert [int(row[0]) for row in reference] == expected
    return {name: next((int(old[0]) for old, new in zip(reference, observed)
                        if old[column] != new[column]), None)
            for column, name in ((1, 'mapRng'), (2, 'gameRng'), (3, 'playerTotals'))}


def validate(run, mode, start, end):
    options = dict(line.split('\t') for line in (run / 'drawing-options.tsv').read_text().splitlines())
    options.pop('MinimalAIDrawing', None)  # Older reports recorded an unused INI key.
    expected = {'MinimizeAITurnSlices': '1', 'EnableGraphicalPaging': '1'}
    if options['EnableViewports'] == '1':
        expected.update(EnableViewports='1', ViewportWidth='20', ViewportHeight='20')
    else:
        expected['EnableViewports'] = '0'
    assert options == expected
    assert (run / 'stack-promotions.tsv').read_text().splitlines() == [f'{turn}\t0' for turn in range(start, end + 1)]
    assert json_file(run / 'saves-before.json') == json_file(run / 'saves-after.json')
    restored = json_file(run / 'installation-integrity.json')
    assert restored and all(entry['matches'] for entry in restored)
    assert not list(run.glob('BenchmarkCheckpoint_T*.CivBeyondSwordSave'))
    manifest = json_file(run / 'manifest.json')
    assert manifest['sourceCommit'] == json_file(lab / 'source-identity.json')['sourceCommit']
    assert manifest['fullDllRecalculation']
    assert manifest['saveSha256'] == json_file(reference_pgo / 'manifest.json')['saveSha256']
    dll = lab / 'variants' / f'clang-{mode}' / 'CvGameCoreDLL.dll'
    assert manifest['dllSha256'] == hashlib.sha256(dll.read_bytes()).hexdigest().upper()
    return options, manifest


def event_data(run, name):
    return (run / name).read_bytes().replace(b'\r\n', b'\n')


def first_event_difference(observed, reference):
    pairs = zip_longest(observed.decode().splitlines(), reference.decode().splitlines())
    for index, (actual, expected) in enumerate(pairs, 1):
        if actual != expected:
            return {'line': index, 'clang': actual, 'reference': expected}
    return None


def compare_decision_state(run, reference_run, start, end):
    kinds = {'C': 'cities', 'G': 'groupsAndMissions', 'U': 'units'}
    differences = dict.fromkeys(kinds.values())

    def keyed_rows(lines, kind):
        marker = f"('{kind}', ".encode('ascii')
        rows = [line for line in lines if line.startswith(marker)]
        by_id = {tuple(map(int, line.split(b', ', 3)[1:3])): line.decode('ascii') for line in rows}
        assert len(by_id) == len(rows), kind
        return by_id

    for turn in range(start, end + 1):
        name = f'decision-state-T{turn}.txt'
        actual = (run / name).read_bytes().splitlines()
        reference = (reference_run / name).read_bytes().splitlines()
        assert actual and reference, name
        for kind, field in kinds.items():
            if differences[field] is not None:
                continue
            current = keyed_rows(actual, kind)
            baseline = keyed_rows(reference, kind)
            if current != baseline:
                keys = sorted(current.keys() | baseline.keys())
                key = next(key for key in keys if current.get(key) != baseline.get(key))
                differences[field] = {'turn': turn, 'owner': key[0], 'id': key[1],
                                      'clang': current.get(key), 'reference': baseline.get(key)}
    return differences


def format_differences(state):
    labels = {'mapRng': 'map RNG', 'gameRng': 'gameplay RNG', 'playerTotals': 'player totals'}
    return [f'{labels[key]} at T{turn}' for key, turn in state.items() if turn is not None]


def compare_matching_prefix(result, previous, state):
    differences = [turn for turn in state.values() if turn is not None]
    end = min(differences) - 1 if differences else result['end']
    turns = end - result['start']
    if turns <= 0:
        return {'turns': 0}
    current = sum(result['turnSeconds'][:turns])
    baseline = sum(previous['turnSeconds'][:turns])
    return {'turns': turns, 'lastMatchingBoundary': end, 'seconds': current,
            'baselineSeconds': baseline, 'timeChangePercent': 100 * (current / baseline - 1)}


def add_row(run, mode, result, state):
    assert (result['start'], result['end']) == (742, 862)
    assert result['runtimeOptions']['EnableViewports'] == '0'
    build_mode = {'no-lto': 'LTO off, PGO off', 'lto': 'Full LTO',
                  'pgo': 'Full LTO + PGO trained on 120 turns'}[mode]
    label = (f'Performance Final x86 `15a486dfc` + compatibility patch '
             f'(Clang 21.1.8 {build_mode}, adaptive pager, viewports off)')
    clock = f'{result["meanBusiestCpuMHz"] / 1000:.3f}' if result['meanBusiestCpuMHz'] is not None else '—'
    row = (f'| {label} | 120 | {result["totalTime"]} | {result["meanSeconds"]:.2f} s | '
           f'{result["p95Seconds"]:.2f} s | {result["slowestSeconds"]:.2f} s ({result["slowestTurn"]}) | '
           f'{result["turnsAtLeast30s"]} | {result["citiesFounded"]} | {result["conquests"]} | '
           f'{result["peakPrivateMiB"]:.1f} | {result["peakWorkingSetMiB"]:.1f} | {clock} |')
    contents = table.read_text(encoding='utf-8')
    if label in contents:
        assert row in contents
        return
    lines = contents.splitlines(keepends=True)
    preceding = ('LTO + fresh PGO (adaptive pager)' if mode in ('no-lto', 'lto')
                 else 'Clang 21.1.8 Full LTO, adaptive pager, viewports off)')
    anchors = [i for i, line in enumerate(lines) if line.startswith('|') and preceding in line]
    assert len(anchors) == 1
    lines.insert(anchors[0] + 1, row + '\n')
    archived_lto = mode == 'no-lto'
    reference = 'archived MSVC LTO' if archived_lto else 'archived MSVC PGO'
    differences = format_differences(result['firstDifferencesAgainstArchivedMsvcLto'] if archived_lto else state)
    state_note = (f'First differences in the player and RNG log against {reference} were ' + ', '.join(differences) + '.'
                  if differences else
                  f'Player totals, map RNG and gameplay RNG match {reference} at all 121 boundaries.')
    city_events_match = result['cityEventsMatchArchivedMsvcLto'] if archived_lto else result['cityEventsMatch']
    events_note = ('City events match.' if city_events_match else 'City events differ.')
    evidence = f'../{lab.name}/runs/{run.name}/clang-summary.json'
    note = (f'The Clang x86 run used LLVM {build_mode} and the original Snofru T742 save. Viewports were off. '
            'Adaptive paging and Minimize AI Turn Time were enabled. The archived MSVC rows use '
            f'an earlier revision. {state_note} {events_note}')
    if archived_lto and 'firstDecisionStateDifferencesAgainstArchivedMsvcLto' in result:
        details = result['firstDecisionStateDifferencesAgainstArchivedMsvcLto']
        turns = [example['turn'] for example in details.values() if example is not None]
        snapshot_note = (f'The first different decision snapshot is at T{min(turns)}.'
                         if turns else 'City, unit, group, and mission snapshots match at all 121 boundaries.')
        note = f'{note} {snapshot_note}'
    if mode == 'pgo':
        diff = result['firstDifferencesAgainstClangLto']
        differences = format_differences(diff)
        extra = ('First differences against Clang LTO were ' + ', '.join(differences) + '.'
                 if differences else 'Player totals and both RNG streams match Clang LTO through T862.')
        note = f'{note} {extra}'
    table.write_text(''.join(lines).rstrip() + f'\n\n{note} [Run data]({evidence})\n', encoding='utf-8')
    print(row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('--mode', choices=('no-lto', 'lto', 'train', 'pgo'), default='lto')
    parser.add_argument('--table', action='store_true')
    args = parser.parse_args()
    run = args.run.resolve()
    result = summarize(run)
    start, end = result['start'], result['end']
    assert start == 742 and end in (746, 862)
    options, manifest = validate(run, args.mode, start, end)
    state = compare_state(run, reference_pgo, start, end)
    result.update(runtimeOptions=options, firstDifferencesAgainstArchivedPgo=state,
                  dllSha256=manifest['dllSha256'])
    if end == 862:
        result['firstDifferencesAgainstArchivedMsvcLto'] = compare_state(run, reference_lto, start, end)
        result['cityEventsMatchArchivedMsvcLto'] = event_data(run, 'city-events.tsv') == event_data(reference_lto, 'city-events.tsv')
        result['firstCombatEventDifferenceAgainstArchivedMsvcLto'] = first_event_difference(
            event_data(run, 'combat-events.tsv'), event_data(reference_lto, 'combat-events.tsv'))
        if (run / f'decision-state-T{start}.txt').is_file():
            result['firstDecisionStateDifferencesAgainstArchivedMsvcLto'] = compare_decision_state(
                run, reference_lto, start, end)
        result['cityEventsMatch'] = event_data(run, 'city-events.tsv') == event_data(reference_pgo, 'city-events.tsv')
        result['firstCombatEventDifference'] = first_event_difference(
            event_data(run, 'combat-events.tsv'), event_data(reference_pgo, 'combat-events.tsv'))
        result['combatEventsMatch'] = result['firstCombatEventDifference'] is None
        archived = json_file(archive / 'summary.json')['results']
        result['archivedMsvcComparisons'] = {}
        for mode in ('lto', 'pgo'):
            previous = archived[mode]
            result['archivedMsvcComparisons'][mode] = {
                'totalSeconds': previous['totalSeconds'],
                'timeChangePercent': 100 * (result['totalSeconds'] / previous['totalSeconds'] - 1),
                'privateChangeMiB': result['peakPrivateMiB'] - previous['peakPrivateMiB'],
            }
        if args.mode == 'no-lto':
            differences = result['firstDifferencesAgainstArchivedMsvcLto'].copy()
            details = result.get('firstDecisionStateDifferencesAgainstArchivedMsvcLto', {})
            differences.update({field: example['turn'] for field, example in details.items() if example is not None})
            result['matchingPrefixAgainstArchivedMsvcLto'] = compare_matching_prefix(
                result, archived['lto'], differences)
        if args.mode in ('no-lto', 'train', 'pgo'):
            clang_lto = lab / 'runs/clang-lto-viewports-off-120'
            result['firstDifferencesAgainstClangLto'] = compare_state(run, clang_lto, start, end)
            result['cityEventsMatchClangLto'] = event_data(run, 'city-events.tsv') == event_data(clang_lto, 'city-events.tsv')
            result['firstCombatEventDifferenceAgainstClangLto'] = first_event_difference(
                event_data(run, 'combat-events.tsv'), event_data(clang_lto, 'combat-events.tsv'))
            previous = json_file(clang_lto / 'clang-summary.json')
            result['clangLtoComparison'] = {
                'totalSeconds': previous['totalSeconds'],
                'timeChangePercent': 100 * (result['totalSeconds'] / previous['totalSeconds'] - 1),
                'privateChangeMiB': result['peakPrivateMiB'] - previous['peakPrivateMiB'],
            }
            result['matchingPrefixAgainstClangLto'] = compare_matching_prefix(
                result, previous, result['firstDifferencesAgainstClangLto'])
        if args.mode == 'pgo':
            training = lab / 'runs/clang-train-viewports-off-120'
            result['firstDifferencesAgainstTraining'] = compare_state(run, training, start, end)
            result['cityEventsMatchTraining'] = event_data(run, 'city-events.tsv') == event_data(training, 'city-events.tsv')
            result['firstCombatEventDifferenceAgainstTraining'] = first_event_difference(
                event_data(run, 'combat-events.tsv'), event_data(training, 'combat-events.tsv'))
    (run / 'clang-summary.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    if args.table:
        assert args.mode != 'train'
        add_row(run, args.mode, result, state)
    print(json.dumps({key: value for key, value in result.items() if key != 'turnSeconds'}, indent=2))


if __name__ == '__main__':
    main()
