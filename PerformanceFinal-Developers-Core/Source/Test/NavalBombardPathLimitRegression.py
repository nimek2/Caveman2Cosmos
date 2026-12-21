"""Actual bombard support selector before/after existing arrival cap is passed.
The second pass uses the identical cap; both retain their final acceptance test.
"""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
from NavalBombardSupportRegression import fixture,loop
old=subprocess.check_output(['git','show','82b36d98b:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
f=function(new,'bool CvUnitAI::AI_seaBombardRange(')
assert f.count('generatePath(pLoopPlot, 0, true, &iPathTurns, bombardMaxTurns)')==2
assert f.count('iPathTurns <= bombardMaxTurns')==2
before=function(fixture,'Result CvUnitAI::oldPass(')
start=before.index('std::vector<std::pair<const CvCity*, int> > supportValues;')if 'supportValues;'in before else before.index('for (CvReachablePlotSet::const_iterator')
end=before.index('Result r=')
fixture=fixture.replace(before,before[:start]+loop(old)+before[end:])
fixture=fixture.replace('int iMaxRange=8','int iMaxRange=trialRange')
fixture=fixture.replace('struct Result {','int trialRange=8;\nstruct Result {',1)
fixture=fixture.replace('for(int trial=0;trial<40000;++trial){plotSet.tiles.clear();','for(int trial=0;trial<40000;++trial){trialRange=int(next()%24);plotSet.tiles.clear();',1)
fixture=fixture.replace('assert(after<before);','assert(after==before);')
fixture=fixture.replace('path queries %ld -> %ld','same path queries %ld -> %ld, capped expansions; final score/ties/exposure identical')
compile_and_run(fixture,'naval_bombard_path_limit')
