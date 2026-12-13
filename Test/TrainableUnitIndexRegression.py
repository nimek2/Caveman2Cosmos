"""Native actual index/cache methods vs pre-index builder; never starts the game."""
import re,subprocess
from NativeRegression import ROOT, function, compile_and_run

REFERENCE='b646a9ed93a57599dbbe78b154e94f1ab2ee8d9b'
for name in ('TrainableUnitIndex.h','TrainableUnitIndex.inl'):
    for dependency in re.findall(r'^#include "([^"]+)"', (ROOT/'Sources'/name).read_text(), re.M):
        assert (ROOT/'Sources'/dependency).is_file(), dependency
city=(ROOT/'Sources/CvCity.cpp').read_text('latin1')
old=subprocess.check_output(['git','show',REFERENCE+':Sources/CvCity.cpp'],cwd=ROOT).decode('latin1')
player=(ROOT/'Sources/CvPlayer.cpp').read_text('latin1')
team=(ROOT/'Sources/CvTeam.cpp').read_text('latin1')
globals_source=(ROOT/'Sources/CvGlobals.cpp').read_text('latin1')
game=(ROOT/'Sources/CvGame.cpp').read_text('latin1')
assert 'TrainableUnitIndex::reset();' in function(team,'void CvTeam::reset(')
tech=function(team,'void CvTeam::setHasTech(')
assert tech.index('m_pabHasTech[eTech] = bNewValue;') < tech.index('TrainableUnitIndex::invalidate(getID());') < tech.index('TradeDecisionCache::technologyChanged(')
read=function(team,'void CvTeam::read(')
assert read.index('m_pabHasTech);') < read.index('TrainableUnitIndex::invalidate(getID());')
for signature in ('void cvInternalGlobals::deleteInfoArrays(', 'void cvInternalGlobals::cacheBonusAssociatedBuildings('):
    assert 'TrainableUnitIndex::reset();' in function(globals_source,signature)
assert globals_source.count('\tcacheBonusAssociatedBuildings();')==2
uninit=function(game,'void CvGame::uninit(')
assert uninit.index('WorldTurn::shutdown();') < uninit.index('TrainableUnitIndex::reset();')

def plain(path):
    return '\n'.join(s for s in path.read_text().splitlines() if not s.startswith(('#include','#pragma once')))

prefix=function(player,'bool CvPlayer::canTrain(')
prefix=prefix[:prefix.index('\n\tif (kUnit.getStateReligion()')]+'\n return tailAllowed[eUnit];\n}\n'
methods='\n'.join(function(city,s) for s in ('void CvCity::populateCanTrainCache(', 'void CvCity::clearCanTrainCache(', 'void CvCity::clearUpgradeCache(', 'bool CvCity::canTrain(UnitTypes', 'void CvCity::invalidateCachedCanTrainForUnit(', 'bool CvCity::copyTrainableUnitCandidates('))
baseline=function(old,'void CvCity::populateCanTrainCache(').replace('CvCity::populateCanTrainCache(', 'CvCity::populateOriginalCache(',1)
new=function(city,'void CvCity::populateCanTrainCache(')
methods=methods.replace(new,new.replace('PROFILE_FUNC();','PROFILE_FUNC();\n if(!indexed){populateOriginalCache(bUnconditional);return;}',1),1)
parts=dict(HEADER=plain(ROOT/'Sources/TrainableUnitIndex.h'),IMPLEMENTATION=plain(ROOT/'Sources/TrainableUnitIndex.inl'),PREFIX=prefix,METHODS=baseline+'\n'+methods)
source=(ROOT/'Test/TrainableUnitIndexFixture.cpp.in').read_text()
for key,value in parts.items():source=source.replace('@'+key+'@',value)
compile_and_run(source,'TrainableUnitIndexRegression',architecture='x86')
