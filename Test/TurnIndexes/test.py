"""Exercise production mission queries, tactical grid and settlement scheduling."""
from pathlib import Path
import os
import shlex
import subprocess
import tempfile

here = Path(__file__).resolve().parent
src = here.parents[1] / 'Sources'


def source(cls):
    return (src / (cls + '.cpp')).read_text(encoding='latin1')


def method(cls, name):
    body = source(cls)
    start = body.index(cls + '::' + name)
    return body[body.rindex('\n', 0, start)+1:body.index('\n}', start)+2]+'\n'


assert 'TurnIndexes::mission(*this)' in method('CvSelectionGroupAI','AI_setMissionAI(')
assert 'TurnIndexes::removed' in method('CvPlayer','deleteSelectionGroup(')
assert 'TurnIndexes::beginRound(SmartUnits::enabled, EmpireAI::enabled' in (src/'PerformanceOptions.inl').read_text()
assert 'PerformanceOptions::resetMap()' in method('CvGame','setCurrentMap(')
assert 'PerformanceOptions::resetMap()' in method('CvMap','reset(')
assert 'TurnIndexes::fullReview' in method('CvPlayerAI','AI_doTurnUnitsPre(')
for name in ('addUnit(', 'removeUnit(', 'unitGameStateCorrections('):
    assert 'TurnIndexes::occupancy' in method('CvPlot',name)
for name in ('setPlotCity(', 'setBonusType(', 'setRevealed(', 'setRevealedOwner('):
    assert 'TurnIndexes::landscape' in method('CvPlot',name)
assert 'TurnIndexes::landscape' in method('CvTeam','processTech(')

queries = ''.join(method('CvPlayerAI', name) for name in (
    'AI_plotTargetMissionAIsInternal(', 'AI_plotTargetMissionAIsInternalinCargoVolume(',
    'AI_plotTargetMissionAIs(', 'AI_plotTargetMissionAIsinCargoVolume(', 'AI_noteMissionAITargetCountChange(',
    'AI_cityTargetUnitsByPath(', 'AI_unitTargetMissionAIs(const CvUnit* pUnit, MissionAITypes* aeMissionAI, int iMissionAICount, const CvSelectionGroup* pSkipSelectionGroup, int iMaxPathTurns'))
player = source('CvPlayer')
a = player.index('const int plots = GC.getMap().numPlots();', player.index('SetActive.CalcDanger'))
grid = player[a:player.index('\n\t\t\t}', a)]
layout = (here.parent/'SmartUnitProcessing/groups.txt').read_text().splitlines()
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    (folder/'methods.inc').write_text(queries+method('CvPlot','setDangerCount(')
        +method('CvPlayer','addPlotDangerSource(')+'void CvPlayer::refresh() {\n'+grid+'\n}\n')
    (folder/'groups.inc').write_text(','.join('{'+','.join(line.split())+'}' for line in layout))
    exe = folder/'indexes'
    subprocess.run([os.getenv('CXX','g++'), '-std=c++14','-O2','-Wall','-Wextra','-Werror',
                    *shlex.split(os.getenv('CXXFLAGS','')), '-I'+str(src), '-I'+tmp,
                    str(here/'indexes.cpp'),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
