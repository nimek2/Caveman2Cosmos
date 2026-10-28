"""Publish V2 only after matched, recalculated game runs and a separate normal build."""
from pathlib import Path
import csv
import hashlib
import json
import re
import statistics
import subprocess
import zipfile
from PackageForumRelease import pe_check

ROOT = Path('C:/civ4-dev/Caveman2Cosmos')
C = ROOT/'Build/PerformanceV2_2026-10-18'
REPO = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(['git', *args], cwd=REPO)


def summarize(run, turns):
    manifest = read(run/'manifest.json')
    assert manifest['fullDllRecalculation'] and manifest['autosaveDisabledInDLL']
    assert 'completed\t1' in (run/'recalculation.tsv').read_text()
    wall = {int(t): float(s) for t,s in re.findall(r'(\d+)\t([\d.]+)', (run/'turn-times.tsv').read_text())}
    assert set(turns) <= wall.keys()
    assert read(run/'saves-before.json') == read(run/'saves-after.json')
    integrity = read(run/'input-integrity.json')
    assert integrity['before'] == integrity['after'] == manifest['saveSha256']
    restored = read(run/'installation-integrity.json')
    assert restored and all(row['matches'] for row in restored)
    for name in ['PythonErr.log', 'PythonErr2.log']:
        assert 'Traceback (most recent call last)' not in (run/name).read_text(errors='replace')
    with (run/'memory-samples.tsv').open() as stream:
        memory_rows = [r for r in csv.DictReader(stream, delimiter='\t') if int(r['turn']) in turns]
    memory = {}
    for field in ['privateBytes', 'workingSetBytes']:
        values = [int(r[field])/2**20 for r in memory_rows]
        assert values
        memory[field] = dict(meanMiB=statistics.mean(values), peakMiB=max(values))
    save_info=dict(line.split('\t',1) for line in (run/'save-info.tsv').read_text(encoding='utf-8-sig').splitlines())
    # Publish world counts and dimensions, omitting the author's local WB pathname.
    save_info={k:v for k,v in save_info.items() if k!='mapScript'}
    return dict(source=manifest['sourceCommit'], saveSha256=manifest['saveSha256'],saveInfo=save_info,
                turns={str(t): wall[t] for t in turns}, mean=statistics.mean(wall[t] for t in turns),
                memory=memory, fullRecalculation=True, saveInventoryUnchanged=True,
                restoredFiles=len(restored), provenance=str(run.relative_to(ROOT)).replace('\\','/'))


def compared(before, after):
    return dict(secondsSaved=before-after, reductionPercent=100*(1-after/before), speedRatio=before/after)


def v1_sentence(change):
    if change['secondsSaved'] >= 0:
        return f"Compared with V1, that is {change['secondsSaved']:.2f} seconds less waiting per turn ({change['reductionPercent']:.1f}%)."
    return f"On this save V2 is {-change['secondsSaved']:.2f} seconds slower per turn than V1 ({-change['reductionPercent']:.1f}%). Both versions remain available."


CHANGES = '''- Movement costs: a flat, generation-stamped cache replaces repeated hash-table lookups.
- Pathfinding: reuse carrier-compatibility results within a read-only search; fast exact road-corridor checks with the normal pathfinder as fallback.
- City defenders: reject unsuitable targets earlier, combine repeated garrison counts, and avoid unnecessary reachability searches for nearby positions.
- Ships: prefer sensible nearby healing/refuge destinations and reject unsuitable attacks before expensive searches.
- Transports: index candidates by role, batch loading reservations, and stop searches when the best possible rendezvous score is already reached.
- Transport fixes: validate the actual revealed landing coast; skip unreachable pickup positions instead of overlooking a later legal coast.
- Aircraft: reuse interceptor candidates while comparing targets.
- Workers: search owned infrastructure candidates directly, skip losing job evaluations, and stop repeated fallback decisions when already waiting at the destination.
- Crime/disease and infiltration units: retain useful local duties and active BuildUp work instead of repeatedly considering distant moves.
- Captured animals and other outcome missions: evaluate useful actions before expanding the reachable map; reuse validated city construction paths.
- City buildings: narrower candidate lists for building effects, AutoBuild and AI construction, while retaining live requirements and replacement checks.
- Interface initialization: handle missing or malformed INI sections without aborting initialization.'''


def bbcode(markdown):
    """Preserve wording; express the same tables/lists in native forum markup."""
    lines=markdown.splitlines();out=[];i=0
    while i<len(lines):
        line=lines[i]
        if line.startswith('| '):
            rows=[]
            while i<len(lines) and lines[i].startswith('| '):
                cells=[x.strip() for x in lines[i].strip('|').split('|')]
                if not all(re.fullmatch(r':?-+:?',x) for x in cells): rows.append(cells)
                i+=1
            out.append('[TABLE]')
            for n,row in enumerate(rows):
                tag='TH' if n==0 else 'TD'
                out.append('[TR]'+''.join('['+tag+']'+x+'[/'+tag+']' for x in row)+'[/TR]')
            out.append('[/TABLE]');continue
        if line.startswith('- '):
            out.append('[LIST]')
            while i<len(lines) and lines[i].startswith('- '):
                out.append('[*]'+lines[i][2:]);i+=1
            out.append('[/LIST]');continue
        out.append(line);i+=1
    return '\n'.join(out)+'\n'


def write_zip(path, payload):
    payload = dict(payload)
    payload['SHA256SUMS.txt'] = ''.join(sha(data)+'  '+name+'\n' for name,data in sorted(payload.items())).encode('utf-8')
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,data in payload.items(): z.writestr(name,data)
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None and set(z.namelist())==set(payload)
        for name,data in payload.items(): assert z.read(name)==data
    return sha(path.read_bytes())


def main():
    plan=read(C/'plan.json');ref=plan['sourceRevision'];baseline=plan['baseline'];v1=plan['v1']
    assert read(C/'status.json')['stage']=='COMPLETE'
    patch_validation=read(C/'patch-validation.json')
    assert all(row['cleanApply'] for row in patch_validation.values())
    assert git('rev-parse','HEAD').decode().strip()==ref
    for variant in ['benchmark','production']:
        assert 'FBuild: OK: Release-build' in (C/variant/'build.log').read_text(errors='replace')
    # Normal release must contain the exact committed source, with no benchmark modifications.
    with zipfile.ZipFile(C/'production/source.zip') as z:
        for name in z.namelist():
            if not name.endswith('/'): assert z.read(name)==(C/'production'/name).read_bytes(),name
    bff=(C/'production/Sources/production.bff').read_text(encoding='latin1')
    assert '/DC2C_BENCHMARK_NO_SAVES' not in bff and '/DC2C_RECALCULATED_BENCHMARK' not in bff
    dll=(C/'production/Build/Release/CvGameCoreDLL.dll').read_bytes();pe_check(dll)
    for marker in [b'AIRoleTiming.log',b'CarrierVerification.log',b'DangerTiming.log']:
        assert marker not in dll,marker
    assert (C/'benchmark/Sources/PortTiming.h').read_bytes()==(ROOT/'Build/PerformanceForum_2026-10-16/performance/Sources/PortTiming.h').read_bytes()
    assert sha((C/'benchmark/Build/Release/CvGameCoreDLL.dll').read_bytes()).upper()==read(C/'v2-snofru/manifest.json')['dllSha256']
    for name in ['v2-snofru','v2-large']: assert read(C/name/'manifest.json')['sourceCommit']==ref
    assert read(C/'v1-large/manifest.json')['sourceCommit']==v1
    assert read(C/'v1-large/manifest.json')['dllSha256']==read(ROOT/'Build/PerformanceForum_2026-10-16/forum-performance-01/manifest.json')['dllSha256']
    assert (C/'v2-snofru/seeds.tsv').read_bytes()==(ROOT/'Build/PerformanceForum_2026-10-16/forum-performance-01/seeds.tsv').read_bytes()
    assert (C/'v2-snofru/seeds.tsv').read_bytes()==(ROOT/'Build/PerformanceForum_2026-10-16/forum-master-01/seeds.tsv').read_bytes()
    assert (C/'v1-large/seeds.tsv').read_bytes()==(C/'v2-large/seeds.tsv').read_bytes()
    assert (C/'v2-large/seeds.tsv').read_bytes()==(ROOT/'Build/AIRoleOptimization_2026-10-17/master-01/seeds.tsv').read_bytes()

    old=read(ROOT/'Build/PerformanceForum_2026-10-16/Results.json')['runs']
    s2=summarize(C/'v2-snofru',plan['snofruTurns'])
    large1=summarize(C/'v1-large',plan['largeTurns']);large2=summarize(C/'v2-large',plan['largeTurns'])
    for row,expected in [(s2,('124','200','73','3863')),(large1,('108','200','125','12626')),(large2,('108','200','125','12626'))]:
        assert tuple(row['saveInfo'][k] for k in ['width','height','totalCities','totalUnits'])==expected
    historical=read(ROOT/'DevExtras/OtherRoleOptimization_2026-10-18.json')['masterHistorical']
    assert list(map(int,historical['turns']))==plan['largeTurns']
    assert large1['saveSha256']==large2['saveSha256']==historical['manifest']['saveSha256']
    assert s2['saveSha256']==old['master']['manifest']['saveSha256']
    sm=old['master']['fullTurn']['mean'];s1=old['performance']['fullTurn']['mean'];lm=historical['wallMean']
    results=dict(source=ref,baseline=baseline,v1=v1,snofru=dict(master=old['master'],v1=old['performance'],v2=s2),
                 large=dict(master=historical,v1=large1,v2=large2),
                 comparisons=dict(snofruVsMaster=compared(sm,s2['mean']),snofruVsV1=compared(s1,s2['mean']),largeVsMaster=compared(lm,large2['mean']),largeVsV1=compared(large1['mean'],large2['mean'])))
    cs=results['comparisons']['snofruVsMaster'];cv=results['comparisons']['snofruVsV1']
    cl=results['comparisons']['largeVsMaster'];clv=results['comparisons']['largeVsV1']
    original=(C/'original-post.txt').read_text(encoding='utf-8')
    forum=original.replace('| Performance | 31.77 seconds |','| Performance | 31.77 seconds |\n| Performance V2 | %.2f seconds |'%s2['mean'])
    # Remove only the new row and recover the original text byte-for-byte.
    assert forum.replace('| Performance V2 | %.2f seconds |\n'%s2['mean'],'')==original
    forum+='''

Performance V2 is now available!

The original text and results above describe V1. Both downloads remain available: choose V1 for the earlier, more conservative version, or V2 for the additional optimizations and more deliberate AI behavior changes.

'''
    forum+=f"On the same Snofru Atomic-era save, V2 averages {s2['mean']:.2f} seconds per full turn: {cs['secondsSaved']:.2f} seconds saved versus Master ({cs['reductionPercent']:.1f}% shorter turns, {cs['speedRatio']:.2f}× processing speed). "+v1_sentence(cv)+'\n\n'
    forum+='''A second, larger test save

Information era; LARGE map, 108×200 tiles; 125 cities and 12,626 units across the map at the start. For comparison, Snofru is Atomic era, Standard 124×200, with 73 cities and 3,863 units.

| Version | Average full turn |
| --- | --- |
'''
    forum+=f"| Master | {lm:.2f} seconds |\n| Performance V1 | {large1['mean']:.2f} seconds |\n| Performance V2 | {large2['mean']:.2f} seconds |\n\n"
    forum+=f"V2 saves {cl['secondsSaved']:.2f} seconds per turn versus Master ({cl['reductionPercent']:.1f}% shorter turns, {cl['speedRatio']:.2f}× processing speed). "+v1_sentence(clv)+'\n\n'
    forum+='''V2 testing: full DLL recalculation before each run, first partial turn and warmup excluded. Snofru: nine complete intervals (744–752); large save: six (2015–2020). V2 Snofru and both large-save Performance runs are fresh; Master and the original Snofru V1 results are reused from the documented earlier tests. The older large-save Master run had additional role probes; V1/V2 use identical probes. The same starting save and random seeds were used within each comparison. AI decisions diverge, so the measurements include changed AI workloads. Gains vary by save and hardware; V2 is not a promise of identical moves or lower memory usage.

Changes in V2

'''+CHANGES+'''

The V2 ZIP includes a normal playable Release DLL, the small Python initialization fix, installation instructions, benchmark documentation, and full plus V1-to-V2 source patches for developers. Saving and autosaving are enabled. No resource-economy or XML rebalance is included. The two benchmark saves are provided in a separate ZIP.
'''
    (C/'FORUM_POST.md').write_text(forum,encoding='utf-8')
    (C/'FORUM_POST_BBCODE.txt').write_text(bbcode(forum),encoding='utf-8')
    changes_log=git('log','--reverse','--format=%h %s',v1+'..'+ref).decode()
    report=['# Performance V2 benchmark and release', '', 'Source: `'+ref+'`', 'Baseline: `'+baseline+'`','V1: `'+v1+'`', '',
            'Machine: Intel Core i7-12700H, Windows 11. Same machine as V1. No compilation during game measurements.', '',
            '## Snofru (Atomic, Standard 124×200, 73 cities / 3863 units)', '',
            '| Turn | Master (s) | V1 (s) | V2 (s) |','| --- | ---: | ---: | ---: |']
    for t in plan['snofruTurns']:
        report.append(f"| {t} | {old['master']['fullTurnSeconds'][str(t)]:.3f} | {old['performance']['fullTurnSeconds'][str(t)]:.3f} | {s2['turns'][str(t)]:.3f} |")
    report+=['', '## Large save (Information, LARGE 108×200, 125 cities / 12626 units)', '', '| Turn | Master (s) | V1 (s) | V2 (s) |','| --- | ---: | ---: | ---: |']
    for t in plan['largeTurns']:report.append(f"| {t} | {historical['turns'][str(t)]:.3f} | {large1['turns'][str(t)]:.3f} | {large2['turns'][str(t)]:.3f} |")
    report+=['','## Process memory (steady intervals)', '', '| Run | Private mean / peak (MiB) | Working set mean / peak (MiB) |','| --- | ---: | ---: |']
    for name,row in [('Snofru V2',s2),('Large V1',large1),('Large V2',large2)]:
        x,y=row['memory']['privateBytes'],row['memory']['workingSetBytes']
        report.append(f"| {name} | {x['meanMiB']:.2f} / {x['peakMiB']:.2f} | {y['meanMiB']:.2f} / {y['peakMiB']:.2f} |")
    report+=['','## Protocol and limitations','',
             '- Fresh V2 Snofru run: 12 callbacks; nine full intervals744–752. Fresh V1/V2 large runs:9callbacks; six full intervals2015–2020.',
             '- Snofru Master/V1 are the original October16 forum runs. Large Master is the documented October17 run; it used additional bounded role probes. It was not rerun for this release.',
             '- Fresh V1/V2 runs use the exact same floating-point-preserving PortTiming observer and original forum Python timing hook. Large Master had extra role probes; this is a historical end-to-end reference, not a perfectly identical instrumentation comparison.',
             '- Full DLL recalculation, identical save hashes and starting random seeds per save; no compiler/game overlap; partial/warmup/final flush intervals omitted.',
             '- Both Performance versions use the same XML and Python in fresh tests (the V2 initialization fix does not rebalance rules).',
             '- Different AI decisions change later game states and workloads. One replay per variant; results are not confidence intervals or isolated function speedups.',
             '- Original saves/inventories unchanged and installed files restored with SHA256 verification after every run.',
             '- Memory is sampled process private bytes and working set, not virtual-address-space exhaustion or per-cache attribution; V2 is not claimed to reduce memory.',
             '- The playable DLL is a separate uninstrumented Release compiled from the same committed V2 source. It contains no automatic play, recalculation bypass, or save blocking.',
             '- See BENCHMARK.json for exact means, per-turn data, memory, source revisions and provenance.', '', '## Changes in V2','',CHANGES,'','## Included commits (V1 to V2)','',changes_log,'',f'Playable DLL SHA256: `{sha(dll)}`.','']
    readme=f'''Caveman2Cosmos Performance V2 — 2026-10-18

Normal playable 32-bit Release DLL. Saves and autosaves are enabled.
V2 source: {ref}
Compatible baseline: C2C master {baseline}
V1 source: {v1}
This replaces the DLL of that matching C2C version; it is not standalone
and is not universally compatible with every SVN revision or other DLL modmod.

INSTALL
1. Close Civilization IV.
2. Back up Assets/CvGameCoreDLL.dll and
   Assets/Python/DataStorage/ScreenResolution.py outside the mod directory.
3. Copy this archive's Assets folder into the matching Caveman2Cosmos folder,
   merging folders and replacing the two files.
4. Start C2C normally and accept DLL recalculation when loading your save.
5. To return to V1/original, close the game and restore both backed-up files.

V2 includes AI heuristic changes as well as optimizations and correctness fixes.
Keep V1 if you prefer its earlier behavior. No XML or economy rebalance is included.
No benchmark hook or logging DLL is shipped. The benchmark copies and production
build are separate; only the normal production DLL is in Assets here.

Snofru: Master {sm:.2f}s; V1 {s1:.2f}s; V2 {s2['mean']:.2f}s.
Large: Master {lm:.2f}s; V1 {large1['mean']:.2f}s; V2 {large2['mean']:.2f}s.
See BENCHMARK.md and BENCHMARK.json for methods, memory and limitations.
The optional benchmark save ZIP is separate from this installation ZIP.

SOURCE
SOURCE/performance-v2.patch: complete runtime Sources + Python diff from baseline.
SOURCE/v1-to-v2.patch: incremental runtime diff from V1.
SOURCE/regression-tests.patch: optional Test-directory diff from baseline.
See SOURCE/DEVELOPERS.txt. Original C2C source license and attribution apply.

Playable DLL SHA256: {sha(dll)}
'''
    developers=f'''Runtime source revision: {ref}
Baseline: {baseline}
V1: {v1}

From a clean matching baseline checkout:
  git apply --check performance-v2.patch
  git apply performance-v2.patch
From a clean V1 checkout instead:
  git apply --check v1-to-v2.patch
  git apply v1-to-v2.patch
Choose ONE runtime patch, not both. Test patch is optional and separate.
Build with the project's standard Tools/MakeDLLRelease.bat and its normal SDK.
No new XML tag or XML rebalance is required. Save recalculation is required.

Release validation: clean normal Release compile; fresh full-recalculation
game replay on both saves, no Python tracebacks; package CRC and SHA256 verified.
The native regressions for individual changes were run in the optimization
campaigns before port/release. They are not all rerun during this packaging task.
New examples: ConstructionCityRouteRegression.py (40000 comparisons),
StrandedPickupRegression.py (30000), OutcomeMissionReachabilityRegression.py
(30000); all passed on Performance. Additional tests accompany the optional
test patch; use the bundled project Python/runtime and legacy VC toolkit.

Save formats and original gameplay assets are retained, but AI heuristics may
change choices. The complete chronological commit list is in BENCHMARK.md.
Performance measurements use disposable instrumented source snapshots with
saving disabled to protect player files. Such DLLs are NOT distributed here.
Normal saving calls and unchanged production source blobs are checked separately.
'''
    payload={'Assets/CvGameCoreDLL.dll':dll,
             'Assets/Python/DataStorage/ScreenResolution.py':git('show',ref+':Assets/Python/DataStorage/ScreenResolution.py'),
             'README.txt':readme.encode('utf-8'),'BENCHMARK.md':'\n'.join(report).encode('utf-8'),
             'BENCHMARK.json':(json.dumps(results,indent=2)+'\n').encode('utf-8'),
             'FORUM_POST.md':forum.encode('utf-8'),'FORUM_POST_BBCODE.txt':bbcode(forum).encode('utf-8'),
             'SOURCE/DEVELOPERS.txt':developers.encode('utf-8'),
             'SOURCE/performance-v2.patch':git('diff','--binary',baseline,ref,'--','Sources','Assets'),
             'SOURCE/v1-to-v2.patch':git('diff','--binary',v1,ref,'--','Sources','Assets'),
             'SOURCE/regression-tests.patch':git('diff','--binary',baseline,ref,'--','Test')}
    assert not git('diff',baseline,ref,'--','Assets/XML','Assets/Modules')
    target=ROOT/f'C2C_Performance_V2_2026-10-18_{ref[:9]}.zip'
    archive_hash=write_zip(target,payload)
    saves={}
    for name,path,expected in [('Snofru_Atomic.CivBeyondSwordSave',ROOT/'RecoveredSaves_2026-10-15/Snofru_Atomic.CivBeyondSwordSave',s2['saveSha256']),
                               ('Large_Information.CivBeyondSwordSave',ROOT/'Build/CrashInvestigation_2026-10-17/reproduction.CivBeyondSwordSave',large2['saveSha256'])]:
        data=path.read_bytes();assert sha(data).upper()==expected;saves[name]=data
    saves['README.txt']=('Benchmark save copies only. Do not extract over your own saves.\nSnofru: Atomic, Standard124x200,73cities/3863units.\nLarge: Information,LARGE108x200,125cities/12626units.\nCounts describe initial loaded world. Accept DLL recalculation.\n').encode('utf-8')
    saves_path=ROOT/'C2C_Performance_V2_Benchmark_Saves.zip'
    saves_hash=write_zip(saves_path,saves)
    validation=dict(source=ref,archive=str(target),archiveSha256=archive_hash,dllSha256=sha(dll),
                    savesArchive=str(saves_path),savesArchiveSha256=saves_hash,normalPlayableRelease=True,
                    originalPostUrl='https://forums.civfanatics.com/threads/performance-make-your-game-2-2-times-faster.705148/',
                    crcVerified=True,originalPostPreservedExceptAddedV2Row=True,patchApplication=patch_validation,comparisons=results['comparisons'])
    (C/'package-validation.json').write_text(json.dumps(validation,indent=2)+'\n')
    for name in ['README.txt','BENCHMARK.md','BENCHMARK.json','FORUM_POST.md','FORUM_POST_BBCODE.txt']:
        (C/name).write_bytes(payload[name])
    docs=REPO/'DevExtras'
    (docs/'PerformanceV2Forum_2026-10-18.txt').write_bytes(payload['FORUM_POST_BBCODE.txt'])
    (docs/'PerformanceV2Benchmark_2026-10-18.md').write_bytes(payload['BENCHMARK.md'])
    (docs/'PerformanceV2Release_2026-10-18.json').write_text(json.dumps(validation,indent=2)+'\n')
    print(json.dumps(validation,indent=2))


if __name__=='__main__':main()
