"""Re-use historical runs and compare five variants on common complete turns."""
from pathlib import Path
import argparse
import csv
import json
import re
import statistics


def mean_stats(values):
    return dict(mean=statistics.mean(values), median=statistics.median(values),
                minimum=min(values), maximum=max(values))


def fingerprints(path):
    return dict(line.split('\t') for line in path.read_text().splitlines())


def load(directory):
    manifest = json.loads((directory/'manifest.json').read_text(encoding='utf-8-sig'))
    assert manifest['fullDllRecalculation'] and manifest['autosaveDisabledInDLL']
    assert manifest['normalProfile']
    assert 'completed\t1' in (directory/'recalculation.tsv').read_text()
    assert not (directory/'PythonErr.log').read_text(errors='replace').strip()
    before = json.loads((directory/'saves-before.json').read_text(encoding='utf-8-sig'))
    after = json.loads((directory/'saves-after.json').read_text(encoding='utf-8-sig'))
    assert before == after, 'Changed save inventory/hash: '+str(directory)
    intervals = {int(t): float(v) for t, v in
                 (line.split('\t') for line in (directory/'turn-times.tsv').read_text().splitlines())}
    complete = {t for t in intervals
                if manifest['startTurn']+2 <= t < manifest['endTurn']-1}
    return manifest, intervals, complete


def summarize(directory, data, turns):
    manifest, intervals, _ = data
    with (directory/'memory-samples.tsv').open(encoding='utf-8-sig') as stream:
        memory = [row for row in csv.DictReader(stream, delimiter='\t') if int(row['turn']) in turns]
    result = dict(directory=str(directory), manifest=manifest, turns=turns,
        fullTurnSeconds={t: intervals[t] for t in turns},
        fullTurnStats=mean_stats([intervals[t] for t in turns]),
        memory={name: mean_stats([int(row[column])/1048576 for row in memory])
                for name, column in [('privateMiB', 'privateBytes'), ('workingSetMiB', 'workingSetBytes')]})
    # Only the master/performance series has this identical light overlay.
    # Keep these scopes separate from routeRev's more detailed observer.
    native = directory/'PathPortTiming.log'
    if native.exists():
        rows = [dict(re.findall(r'(\w+)=([^\s]+)', line)) for line in native.read_text().splitlines()]
        result['nativeScopes'] = {}
        for scope in ('MOVES', 'PATH', 'HEURISTIC'):
            selected = [row for row in rows if row.get('scope') == scope and int(row['turn']) in turns]
            result['nativeScopes'][scope] = dict(
                calls=sum(int(row['calls']) for row in selected),
                sampledSecondsPerTurn=sum(float(row['totalMs']) for row in selected)/1000/len(turns),
                estimatedSecondsPerTurn=sum(float(row['totalMs'])*int(row['calls'])/int(row['samples'])
                    for row in selected if int(row['samples']))/1000/len(turns))
    return result


def main():
    parser = argparse.ArgumentParser()
    for name in ('master', 'performance-before', 'performance-after', 'mod-before', 'mod-after'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    directories = {name: getattr(args, name) for name in
                   ('master', 'performance_before', 'performance_after', 'mod_before', 'mod_after')}
    data = {name: load(directory) for name, directory in directories.items()}
    assert len({item[0]['saveSha256'] for item in data.values()}) == 1
    assert len({(directory/'seeds.tsv').read_text().strip() for directory in directories.values()}) == 1
    turns = sorted(set.intersection(*(item[2] for item in data.values())))
    assert len(turns) >= 5, 'Need multiple common complete turns'
    runs = {name: summarize(directory, data[name], turns) for name, directory in directories.items()}
    changes = {}
    for name in ('performance', 'mod'):
        before = runs[name+'_before']['fullTurnStats']['mean']
        after = runs[name+'_after']['fullTurnStats']['mean']
        a = fingerprints(directories[name+'_before']/'state.tsv')
        b = fingerprints(directories[name+'_after']/'state.tsv')
        changes[name] = dict(savingSeconds=before-after, savingPercent=100*(before-after)/before,
                            stateParity={t: a[str(t)] == b[str(t)] for t in turns})
    result = dict(turns=turns, runs=runs, changes=changes, notes=[
        'Only performance_after is a new in-game run; all other rows reuse existing logs.',
        'Every row uses the same input save, initial MapRand/SorenRand seeds and common complete turns.',
        'Partial, warmup and final incomplete intervals are excluded.',
        'The master/performance series shares a light timing overlay; routeRev has a separate detailed observer.',
        'Different AI trajectories and separate sessions prevent attributing whole-turn differences solely to one optimization.',
        'Memory values are sampled process memory, not the size of a new cache.'])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2)+'\n', encoding='utf8')
    print('Common turns:', turns)
    for name, run in runs.items():
        print(name, 'turn', round(run['fullTurnStats']['mean'], 4),
              'private mean', round(run['memory']['privateMiB']['mean'], 2),
              'private peak', round(run['memory']['privateMiB']['maximum'], 2))
    print('Changes:', json.dumps(changes))


if __name__ == '__main__':
    main()
