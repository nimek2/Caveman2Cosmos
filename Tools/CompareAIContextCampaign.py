"""Validate recalculated runs and compare light DLLs, times and memory.

Host Python 3. Never compares heavy diagnostics against light timing runs.
The first partial interval and first complete cache-warmup turn are excluded.
"""
import argparse
import csv
import hashlib
import json
import re
import statistics as st
from pathlib import Path


def read_run(folder):
    manifest = json.loads((folder/'manifest.json').read_text(encoding='utf-8-sig'))
    assert manifest['fullDllRecalculation'] and manifest['timingOnly']
    logs = folder/'profile/Logs'
    assert 'COMPLETE full CvGame::recalculateModifiers' in (logs/'BenchmarkRecalculation.log').read_text()
    assert not (logs/'PythonErr.log').read_text().strip(), str(folder)
    first = manifest['startTurn'] + 2
    times = {int(t): float(v) for t, v in (row.split('\t') for row in
             (folder/'turn-times.tsv').read_text().splitlines()) if int(t) >= first}
    assert sorted(times) == list(range(first, manifest['endTurn'])), times
    samples = list(csv.DictReader((folder/'memory-samples.tsv').open(), delimiter='\t'))
    samples = [r for r in samples if int(r['turn']) in times]
    private = [int(r['privateBytes'])/1048576 for r in samples]
    working = [int(r['workingSetBytes'])/1048576 for r in samples]
    scopes = {}
    scope_logs = list(logs.glob('PerfComparison_*.log'))
    assert len(scope_logs) == 1
    for line in scope_logs[0].read_text().splitlines():
        if 'PERF_SCOPE ' not in line:
            continue
        row = dict(re.findall(r'(\w+)=([^\s]+)', line))
        if int(row['turn']) in times:
            scopes.setdefault(row['scope'], {})[int(row['turn'])] = float(row['totalMs'])/1000
    fingerprints = {}
    for name in ('state.tsv', 'economy-state.tsv'):
        path = folder/name
        if path.exists():
            fingerprints[name] = {int(t): digest for t, digest in
                (row.split('\t') for row in path.read_text().splitlines()) if int(t) >= first}
    return {'manifest': manifest, 'turns': times, 'meanSeconds': st.mean(times.values()),
            'medianSeconds': st.median(times.values()), 'privateMedianMiB': st.median(private),
            'privateMaxMiB': max(private), 'workingMedianMiB': st.median(working),
            'scopes': scopes, 'scopeMedians': {k: st.median(v.values()) for k,v in scopes.items()},
            'fingerprints': fingerprints}


def restored(run):
    backup = run.parent/'original-files'
    mod = Path(json.loads((run/'manifest.json').read_text(encoding='utf-8-sig'))['modDirectory'])
    outer = run.parent.with_name(run.parent.name+'-xml-backup')
    records = json.loads((backup/'runtime-manifest.json').read_text(encoding='utf-8-sig'))
    for row in records:
        target = Path(row['target'])
        # RunStage's master wrapper first overlays XML plus two Python files.
        # Its outer backup is the original installation, not the inner snapshot
        # taken while those master assets are temporarily installed.
        original = outer/target.relative_to(mod/'Assets')
        if not original.exists():
            original = Path(row['backup'])
        assert target.read_bytes() == original.read_bytes(), row['target']
    if outer.exists():
        for original in outer.rglob('*'):
            if original.is_file():
                assert original.read_bytes() == (mod/'Assets'/original.relative_to(outer)).read_bytes()
    assert (mod/'Assets/CvGameCoreDLL.dll').read_bytes() == (backup/'CvGameCoreDLL.dll').read_bytes()
    assert not (mod/'Assets/AIPerfBenchmark.active').exists()
    assert not (mod/'Assets/Python/AIPerfBenchmark.py').exists()
    return True


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--runs', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--route-repeats', type=int, default=1)
    parser.add_argument('--performance-repeats', type=int, default=1)
    parser.add_argument('--dlls', type=Path, required=True)
    args = parser.parse_args()
    labels = ['performance-before', 'route-before', 'route-after', 'performance-after']
    labels += [label+'-'+str(repeat) for repeat in range(2,args.route_repeats+1)
               for label in ('route-before','route-after')]
    labels += [label+'-'+str(repeat) for repeat in range(2,args.performance_repeats+1)
               for label in ('performance-before','performance-after')]
    folders = {}
    bases = {}
    for label in labels:
        parts = label.rsplit('-',1)
        base, suffix = (parts[0], '-'+parts[1]) if parts[1].isdigit() else (label,'')
        folders[label] = args.runs/('ai-context-'+base+'-light'+suffix)/'Baseline'
        bases[label] = base
    data = {label: read_run(path) for label,path in folders.items()}
    for label, row in data.items():
        source = args.dlls/(bases[label]+'-light-src')
        dll = source/'Build/RecalculatedReference/CvGameCoreDLL.dll'
        assert hashlib.sha256(dll.read_bytes()).hexdigest().upper() == row['manifest']['dllSha256']
        row['sourceCommit'] = (source/'reference.txt').read_text().strip()
    saves = {r['manifest']['saveSha256'] for r in data.values()}
    assert len(saves) == 1
    comparisons = {}
    for branch in ('performance','route'):
        before, after = data[branch+'-before'], data[branch+'-after']
        assert before['turns'].keys() == after['turns'].keys()
        selected = {phase: [v for k,v in data.items() if bases[k] == branch+'-'+phase]
                    for phase in ('before','after')}
        means = {phase: st.mean(t for v in rows for t in v['turns'].values())
                 for phase,rows in selected.items()}
        comparisons[branch] = {'meanDeltaSeconds': means['after']-means['before'],
            'meanBeforeSeconds': means['before'], 'meanAfterSeconds': means['after'],
            'meanChangePercent': 100*(means['after']/means['before']-1),
            'samplesEach': len(selected['before'])*len(before['turns']),
            'privateMedianChangeMiB': st.median(v['privateMedianMiB'] for v in selected['after'])-st.median(v['privateMedianMiB'] for v in selected['before']),
            'fingerprints': {name: before['fingerprints'].get(name)==after['fingerprints'].get(name)
                             for name in before['fingerprints']}}
        repeats = len(selected['before'])
        comparisons[branch]['fingerprintsByRepeat'] = [
            {name: old['fingerprints'].get(name)==new['fingerprints'].get(name)
             for name in old['fingerprints']}
            for old,new in zip(selected['before'],selected['after'])]
        comparisons[branch]['sameDllRepeatFingerprints'] = {
            phase: all(v['fingerprints']==selected[phase][0]['fingerprints']
                       for v in selected[phase][1:])
            for phase in ('before','after')} if repeats>1 else {}
    for folder in folders.values():
        restored(folder)
    original = args.runs.parent/'LateSaveMasterMod_2026-10-13/Snofru-standard4.CivBeyondSwordSave'
    assert hashlib.sha256(original.read_bytes()).hexdigest().upper() in saves
    result = {'runs': data, 'comparisons': comparisons, 'restorationVerified': True}
    args.output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({'runs': {k: {x:v[x] for x in ('meanSeconds','medianSeconds','privateMedianMiB','scopeMedians')} for k,v in data.items()}, 'comparisons': comparisons},indent=2))
