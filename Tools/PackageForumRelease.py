"""Package the normal Release DLL, never the diagnostic DLLs, after two verified runs."""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import subprocess
import zipfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pe_check(data):
    assert data[:2] == b'MZ'
    offset = struct.unpack_from('<I', data, 0x3c)[0]
    assert data[offset:offset+4] == b'PE\0\0'
    assert struct.unpack_from('<H', data, offset+4)[0] == 0x14c, 'Expected x86 DLL'
    flags = struct.unpack_from('<H', data, offset+22)[0]
    assert flags & 0x2000 and flags & 0x20, 'Expected DLL and large-address-aware flags'
    assert struct.unpack_from('<H', data, offset+24)[0] == 0x10b
    for marker in (b'recalculateModifiersForBenchmark', b'C2C_AI_BENCH_OUTPUT',
                   b'AIPerfBenchmark.active', b'PathPortTiming.log'):
        assert marker not in data, 'Diagnostic code in playable DLL: '+str(marker)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--workspace-root', type=Path, default=Path('C:/civ4-dev/Caveman2Cosmos'))
    a = p.parse_args()
    repo = Path(__file__).resolve().parents[1]
    workspace = a.workspace_root.resolve()
    campaign = workspace/'Build/PerformanceForum_2026-10-16'
    plan = json.loads((campaign/'release-plan.json').read_text())
    result = json.loads((campaign/'Results.json').read_text())
    assert result['turns'] == plan['expectedComparedTurns']
    assert set(result['runs']) == {'master', 'performance'}
    for label in ('master', 'performance', 'production'):
        assert 'FBuild: OK: Release-build' in (campaign/label/'build.log').read_text(errors='replace')
    for label, row in result['runs'].items():
        assert row['manifest']['fullDllRecalculation']
        assert row['manifest']['saveSha256'].lower() == '0744e0047e5d7db0493dbfaa3058f2ec78f9d32160b24c3aa1991e4afe887226'
        assert len(row['fullTurnSeconds']) == 9
    assert (campaign/'source-save-before.sha256').read_text() == (campaign/'source-save-after.sha256').read_text()
    source_ref = plan['references']['performance']
    master_ref = plan['references']['master']
    assert (campaign/'production/source-commit.txt').read_text().strip() == source_ref
    # All tracked production sources must still be the archived release revision.
    with zipfile.ZipFile(campaign/'production/source.zip') as source:
        for name in source.namelist():
            if not name.endswith('/'):
                assert (campaign/'production'/name).read_bytes() == source.read(name), name
    assert not (campaign/'production/Sources/PortTiming.h').exists()
    bff = (campaign/'production/Sources/production.bff').read_text(encoding='latin1')
    assert '/DC2C_RECALCULATED_BENCHMARK' not in bff
    assert '/DC2C_BENCHMARK_NO_SAVES' not in bff
    dll = (campaign/'production/Build/Release/CvGameCoreDLL.dll').read_bytes()
    pe_check(dll)
    patch = subprocess.check_output(['git', 'diff', '--binary', master_ref, source_ref, '--', 'Sources'], cwd=repo)
    assert patch and b'diff --git a/Sources/' in patch
    assert not subprocess.check_output(['git', 'diff', master_ref, source_ref, '--', 'Assets'], cwd=repo)

    old = result['runs']['master']
    new = result['runs']['performance']
    before = old['fullTurn']['mean']
    after = new['fullTurn']['mean']
    saved = before-after
    percent = saved/before*100
    ratio = before/after
    headline = f'{percent:.0f}% shorter turns — {saved:.1f} seconds saved per turn'
    optimizations = '''- **Pathfinding:** reuse land heuristics and group movement limits within a search.
- **Reachable tiles:** faster membership checks and reusable search frontiers.
- **Workers:** reject poor or invalid jobs before expensive route searches.
- **City defenders:** prune hopeless reinforcement searches and check nearby forts first.
- **Crime/disease units:** narrow the cities needing help and reuse validated paths, including promotion and BuildUp effects.
- **AI contracts:** filter eligible units earlier and reuse hypothetical bid paths.
- **Danger checks:** stop boolean searches at the first threat; remove expensive diagnostic formatting from normal Release builds.
- **City resource effects:** faster disabled-building lookups and skip effects with no contribution.'''
    fixes = '''- Fixed a worker fallback checking the previous failed destination instead of the current candidate.
- Corrected the reversed safe-range cache update condition.
- Separated boolean safety answers from numeric danger scores; confined safety reuse to a single read-only search.
- Fixed an incomplete reachability cache key that omitted the border-distance limit.
- Property-control decisions now account for active promotions and BuildUp effects, including effects lost when moving.'''
    forum = f'''# C2C performance DLL: {headline}

Same Atomic-era save. Same XML. Much less waiting for the next turn.

| Version | Average full turn |
| --- | ---: |
| Master | {before:.2f} s |
| Performance | **{after:.2f} s** |

That's **{saved:.2f} seconds less waiting per turn ({percent:.1f}%)**, or about **{ratio:.2f}× the turn-processing speed** on this test save: 73 cities and 3,863 units across the map.

**What was optimized**

{optimizations}

**What was fixed**

{fixes}

**How it was measured:** two fresh 12-round in-game benchmark runs, full DLL recalculation before play, identical light logging and compiler settings. Startup, warmup and shutdown-boundary intervals were excluded; the table covers the same nine complete turn intervals (744–752). Same save, starting random seeds, PC and game assets. AI decisions can diverge, so this is an end-to-end gameplay comparison, not a promise of identical moves or the same gain on every save.

The attached ZIP contains a normal playable Release DLL, installation instructions, detailed results and a source patch. Saves and autosaves are enabled. It targets C2C master `{master_ref[:9]}`; XML and the economy rules are unchanged. Back up your existing DLL and accept the DLL recalculation prompt when loading a save.
'''
    lines = ['# Fresh master vs performance comparison — 2026-10-16', '',
             f'Master source: `{master_ref}`', f'Performance/normal Release source: `{source_ref}`', '',
             '| Round | Master (s) | Performance (s) | Saved (s) |', '| --- | ---: | ---: | ---: |']
    for turn in result['turns']:
        x = old['fullTurnSeconds'][str(turn)]
        y = new['fullTurnSeconds'][str(turn)]
        lines.append(f'| {turn} | {x:.3f} | {y:.3f} | {x-y:.3f} |')
    lines += [f'| **Mean** | **{before:.3f}** | **{after:.3f}** | **{saved:.3f}** |', '',
              f'Full-turn time reduction: **{percent:.2f}%**; processing speed ratio: **{ratio:.3f}×**.', '',
              '| Process memory (MiB) | Master average / peak | Performance average / peak |',
              '| --- | ---: | ---: |']
    for field, label in [('privateMiB', 'Private bytes'), ('workingSetMiB', 'Working set')]:
        x, y = old['memory'][field], new['memory'][field]
        lines.append(f"| {label} | {x['mean']:.2f} / {x['maximum']:.2f} | {y['mean']:.2f} / {y['maximum']:.2f} |")
    lines += ['', '## Protocol and limits', '',
              '- One fresh master run and one fresh performance run, serially, 12 rounds each. No compilation during gameplay.',
              '- Full DLL recalculation verified before timing. Same save, starting seeds and XML/Python assets.',
              '- Nine common complete intervals 744–752; partial/warmup/end intervals excluded.',
              '- Whole turns measured externally at BeginGameTurn; no sum of nested sampled timers.',
              '- Both diagnostic builds use the same lightweight, floating-point-state-preserving observer.',
              '- The download is a separate uninstrumented normal Release build of the identical performance source revision. No no-save hooks, benchmark events or automatic play are included.',
              '- AI trajectories can differ. These are full-game results on one save, not an isolated function benchmark or a guarantee for all hardware/saves.',
              '- Input save SHA256: `0744E0047E5D7DB0493DBFAA3058F2EC78F9D32160B24C3AA1991E4AFE887226`.',
              '- Original input save unchanged; installed mod/INI files restored; original save inventories and hashes verified unchanged.',
              f'- Playable DLL SHA256: `{sha(dll)}`.', '', '## Optimizations', '', optimizations,
              '', '## Correctness fixes', '', fixes, '']
    hardware_path = campaign/'hardware.json'
    if hardware_path.exists():
        hardware = json.loads(hardware_path.read_text(encoding='utf-8-sig'))
        lines += ['## Test machine', '', hardware['cpu']['Name']+'; '+hardware['os']['Caption']+'.', '']
    report = '\n'.join(lines)
    readme = f'''Caveman2Cosmos Performance DLL — 2026-10-16

Normal playable 32-bit Release DLL. Saving and autosaving are enabled.
Source revision: {source_ref}
Compatible baseline: C2C master {master_ref}
This is a DLL replacement for that matching C2C version, not a standalone mod
or a universally compatible DLL for every SVN revision or other modmod.
No XML, new resource economy, benchmark hooks or SDK files are included.

INSTALL
1. Close Civilization IV.
2. Back up your mod's Assets/CvGameCoreDLL.dll outside the mod folder.
3. Copy this archive's Assets/CvGameCoreDLL.dll into your matching
   Beyond the Sword/Mods/Caveman2Cosmos/Assets folder, replacing the DLL.
4. Start C2C normally. Accept the DLL recalculation prompt when loading a save.
5. To revert, close the game and restore your original DLL.

RESULT
Master {before:.2f} s -> Performance {after:.2f} s average full turn.
{saved:.2f} s saved ({percent:.1f}% shorter turn time) on one Atomic-era save.
See BENCHMARK.md for the measured rounds, memory and limitations.
AI decisions may change. Please keep save backups and report regressions.

SOURCE
SOURCE/performance.patch is the Sources-only diff from baseline to this
performance revision, supplied for community review/rebuilding.
The existing C2C source license and attribution apply; the patch is not an SDK.

DLL SHA256: {sha(dll)}
'''
    payload = {'Assets/CvGameCoreDLL.dll': dll,
               'README.txt': readme.encode('utf-8'),
               'BENCHMARK.md': report.encode('utf-8'),
               'FORUM_POST.md': forum.encode('utf-8'),
               'SOURCE/performance.patch': patch}
    payload['SHA256SUMS.txt'] = ''.join(sha(data)+'  '+name+'\n' for name, data in sorted(payload.items())).encode('ascii')
    target = workspace/f'C2C_Performance_2026-10-16_{source_ref[:9]}.zip'
    with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data in payload.items():
            z.writestr(name, data)
    with zipfile.ZipFile(target) as z:
        assert z.testzip() is None
        assert set(z.namelist()) == set(payload)
        for name, data in payload.items():
            assert z.read(name) == data
        pe_check(z.read('Assets/CvGameCoreDLL.dll'))
    docs = repo/'DevExtras'
    docs.mkdir(exist_ok=True)
    (docs/'PerformanceForum_2026-10-16.md').write_text(forum, encoding='utf-8')
    (docs/'PerformanceReleaseBenchmark_2026-10-16.md').write_text(report, encoding='utf-8')
    metadata = dict(archive=str(target), archiveSha256=sha(target.read_bytes()),
                    dllSha256=sha(dll), sourceRevision=source_ref, baseline=master_ref,
                    secondsSaved=saved, timeReductionPercent=percent,
                    normalPlayableRelease=True, archiveCRCVerified=True)
    (campaign/'package-validation.json').write_text(json.dumps(metadata, indent=2)+'\n')
    print(json.dumps(metadata, indent=2))


if __name__ == '__main__':
    main()
