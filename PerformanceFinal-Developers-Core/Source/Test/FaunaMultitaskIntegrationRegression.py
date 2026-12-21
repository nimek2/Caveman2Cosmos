"""PerformanceFinal worker integration and unchanged serialization contracts."""
import re,subprocess
from NativeRegression import ROOT,function

BASE='191cbf4acd57c512a1dbef07ea15770f7f3572dc'
DONOR='681730f366fe69f714a59959343ffc21507f1435'
git=lambda *args:subprocess.check_output(['git',*args],cwd=ROOT).decode('latin1').replace('\r\n','\n')
read=lambda n:(ROOT/'Sources'/n).read_text(encoding='latin1')
for name in ['FaunaMultitask.cpp','FaunaMultitask.h','FaunaMultitaskKernel.h','FaunaPersistentWorker.h','NpcSpawnSnapshot.inl']:
 actual=read(name);original=git('show',DONOR+':Sources/'+name)
 if name=='FaunaMultitask.cpp':
  assert 'return 0;' in function(actual,'static int mode()')
  actual=actual.replace(function(actual,'static int mode()'),function(original,'static int mode()'),1)
 assert actual==original,name
game=read('CvGame.cpp');turn=function(game,'void CvGame::doTurn(')
markers=['FaunaMultitask::beginRound(', 'doDeals();','FaunaMultitask::finishRound();','FaunaMultitask::takeBarbarianCreation()', 'FaunaMultitask::takeDeferredSpawn(i)','FaunaMultitask::endRound();','preEndGameTurn(','incrementGameTurn();']
positions=[turn.index(x) for x in markers];assert positions==sorted(positions)
for name in ['beginRound(', 'finishRound();','endRound();']:assert turn.count('FaunaMultitask::'+name)==1
assert 'doEndRoundProduction' not in turn and 'AI_updateAssignWork' not in turn
assert 'deferProduction' not in function(read('CvCity.cpp'),'void CvCity::doTurn(')
assert 'FaunaMultitask::deferNpcMoves(player)' in function(game,'void CvGame::updateMoves(')
assert 'FaunaMultitask::deferPlayerTurn(*this)' in function(read('CvPlayer.cpp'),'void CvPlayer::setTurnActive(')
assert 'FaunaMultitask::frozenAnimalEntry(*this,*pPlot)' in function(read('CvUnit.cpp'),'bool CvUnit::canEnterPlot(')
for cls in ['CvGame','CvPlayer','CvUnit','CvPlot']:
 prior=git('show',BASE+':Sources/'+cls+'.cpp')
 for action in ['read','write']:
  sig='void '+cls+'::'+action+'('
  typed=lambda t:re.sub(r'gDLL\s*->\s*getText\s*\(', 'worldTurnText(',t)
  assert typed(function(read(cls+'.cpp'),sig))==typed(function(prior,sig)),(cls,action)
for sig in ['void CvPlot::setPlotType(', 'void CvPlot::setTerrainType(', 'void CvPlot::setFeatureType(', 'void CvPlot::setBonusType(', 'void CvPlot::setImprovementType(']:
 assert function(read('CvPlot.cpp'),sig).count('FaunaMultitask::staticPlotChanged();')==1
assert 'WorldTurn::originalDll()' in function(read('CvGlobals.h'),'DllExport CvDLLUtilityIFaceBase* getDLLIFaceNonInl(')
# Asset persistence and labels are checked by FaunaMultitaskOptionsRegression.
# Integration checks must also work after the port has been committed.
print('PASS exact donor NPC kernel/capture/apply/lifecycle, PF production rollback, once-only coordinator order, terrain invalidation, original EXE interface and unchanged game/player/unit/plot serialization')
