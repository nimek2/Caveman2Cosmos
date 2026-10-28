"""Two matched benchmarks and a separate untouched playable Release build."""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import zipfile

repo = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--workspace-root', type=Path, default=Path('C:/civ4-dev/Caveman2Cosmos'))
a = p.parse_args()
workspace = a.workspace_root.resolve()
campaign = workspace/'Build/PerformanceForum_2026-10-16'
if campaign.exists():
    raise RuntimeError('Use a new campaign directory, never overwrite results.')
campaign.mkdir()
refs = {label: subprocess.check_output(['git', 'rev-parse', ref], cwd=repo, text=True).strip()
        for label, ref in [('master', 'master'), ('performance', 'performance')]}
assert not subprocess.check_output(['git', 'diff', refs['master'], refs['performance'], '--', 'Assets'], cwd=repo, text=True)
headers = []
for label, ref in refs.items():
    dest = campaign/label
    subprocess.run([sys.executable, str(workspace/'Tools/PrepareDangerBenchmark.py'),
                    '--repository', str(repo), '--revision', ref, '--output', str(dest), '--light'], check=True)
    path = dest/'Sources/PortTiming.h'
    s = path.read_text(encoding='latin1')
    s = s.replace('#include "CvGameAI.h"', '#include "CvGameAI.h"\n#include <float.h>')
    s = s.replace('if(!dir)return;', 'if(!dir)return;\n  const unsigned int fp=_controlfp(0,0);', 1)
    s = s.replace('if(!file)return;', 'if(!file)break;')
    s = s.replace('fclose(file);r.flushed=true;\n  }',
                  'fclose(file);r.flushed=true;\n  }\n  _controlfp(fp,_MCW_PC|_MCW_RC|_MCW_EM|_MCW_IC);')
    assert '_controlfp(fp,' in s
    path.write_text(s, encoding='latin1')
    headers.append(path.read_bytes())
    # Dismiss only the benchmark's initial question. The copied hook then
    # invokes the real full recalculation before any turn is timed.
    path = dest/'Sources/CvDLLButtonPopup.cpp'
    s = path.read_text(encoding='latin1')
    pos = s.index('{', s.index('bool CvDLLButtonPopup::launchModifierRecalculationPopup('))+1
    hook = r'''
#ifdef C2C_RECALCULATED_BENCHMARK
 const CvString forumBenchmarkMarker=GC.getInitCore().getDLLPath()+"\\AIPerfBenchmark.active";
 if(GetFileAttributesA(forumBenchmarkMarker.c_str())!=INVALID_FILE_ATTRIBUTES)return false;
#endif
'''
    path.write_text(s[:pos]+hook+s[pos:], encoding='latin1')
    m = json.loads((dest/'snapshot.json').read_text())
    m.update(fpuPreservingObserver=True, matchedForumBenchmark=True)
    (dest/'snapshot.json').write_text(json.dumps(m, indent=2)+'\n')
assert headers[0] == headers[1]
dest = campaign/'production'
dest.mkdir()
archive = dest/'source.zip'
subprocess.run(['git', 'archive', '--format=zip', '-o', str(archive), refs['performance'], 'Sources'], cwd=repo, check=True)
with zipfile.ZipFile(archive) as z:
    z.extractall(dest)
src = dest/'Sources'
deps = workspace/'Build/deps'
bff = (src/'fbuild.bff').read_text(encoding='latin1')
for old, new in [
    ("$BUILD_DIR$\\deps\\Microsoft Visual C++ Toolkit 2003", deps/'Microsoft Visual C++ Toolkit 2003'),
    ("$BUILD_DIR$\\deps\\Microsoft SDKs\\Windows\\v6.0", deps/'Microsoft SDKs/Windows/v6.0'),
    ("$BUILD_DIR$/deps", deps)]:
    bff = bff.replace(old, str(new).replace('\\', '/'))
# No added macro, profiler, recalc hook or save-blocking code in this build.
(src/'production.bff').write_text(bff, encoding='latin1')
assert not (src/'PortTiming.h').exists()
assert 'recalculateModifiersForBenchmark' not in (src/'CyGameInterface.cpp').read_text(encoding='latin1')
assert 'gDLL->getEngineIFace()->SaveGame' in (src/'CyGame.cpp').read_text(encoding='latin1')
(dest/'source-commit.txt').write_text(refs['performance']+'\n')
source_blobs = {name: subprocess.check_output(['git', 'rev-parse', refs['performance']+':Sources/'+name],
                                            cwd=repo, text=True).strip()
                for name in ('CvUnitAI.cpp', 'CvReachablePlotSet.cpp', 'CvPathGenerator.cpp', 'CvPlayerAI.cpp', 'CyGame.cpp')}
(campaign/'release-plan.json').write_text(json.dumps(dict(
    references=refs, productionSourceBlobs=source_blobs, roundsPerRun=12,
    expectedComparedTurns=list(range(744, 753)), sameAssets=True), indent=2)+'\n')
print('Prepared matched benchmark builds and normal playable Release:', campaign)
