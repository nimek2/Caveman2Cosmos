"""Audit disposable timing overlays and the untouched playable source snapshot."""
from pathlib import Path
import ast
import json
import re
import subprocess

workspace = Path('C:/civ4-dev/Caveman2Cosmos')
campaign = workspace/'Build/PerformanceForum_2026-10-16'
plan = json.loads((campaign/'release-plan.json').read_text())
tree = ast.parse((workspace/'Test/DangerTelemetryRegression.py').read_text())
ns = {'re': re}
for node in tree.body:
    if isinstance(node, ast.FunctionDef) and node.name in ('tokens', 'strip'):
        exec(compile(ast.Module(body=[node], type_ignores=[]), '<overlay audit>', 'exec'), ns)
checked = []
for label, revision in plan['references'].items():
    snapshot = campaign/label
    for name in ('CvPathGenerator.cpp', 'CvGameCoreUtils.cpp', 'CvPlayer.cpp', 'CvUnitAI.cpp',
                 'CvReachablePlotSet.cpp', 'CvPlayerAI.cpp', 'CvCityAI.cpp', 'CvSelectionGroup.cpp'):
        original = subprocess.check_output(['git', 'show', revision+':Sources/'+name], cwd=workspace).decode('latin1')
        current = (snapshot/'Sources'/name).read_text(encoding='latin1')
        assert ns['tokens'](original) == ns['tokens'](ns['strip'](current)), label+'/'+name
        checked.append(label+'/'+name)
    observer = (snapshot/'Sources/PortTiming.h').read_text(encoding='latin1')
    assert '_controlfp(fp,' in observer
    game = (snapshot/'Sources/CvGame.cpp').read_text(encoding='latin1')
    assert not re.search(r'^\s*gDLL->getEngineIFace\(\)->AutoSave', game, re.M)
    assert 'recalculateModifiersForBenchmark' in (snapshot/'Sources/CyGameInterface.cpp').read_text(encoding='latin1')
assert (campaign/'master/Sources/PortTiming.h').read_bytes() == (campaign/'performance/Sources/PortTiming.h').read_bytes()
result = dict(passed=True, preservedAIAndPathfinding=checked,
              matchedFpuPreservingObserver=True, fullRecalculationEntry=True)
(campaign/'overlay-audit.json').write_text(json.dumps(result, indent=2)+'\n')
print('PASS: matched observers, real recalculation, AI/pathfinding tokens unchanged in both benchmark overlays')
