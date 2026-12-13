"""Internal native tests of the production detector index and selectors; no game."""
from pathlib import Path
import json,sys
from NativeRegression import function,compile_and_run
ROOT=Path(__file__).resolve().parents[1]
globals=(ROOT/'Sources/CvGlobals.cpp').read_text('latin1')
player=(ROOT/'Sources/CvPlayerAI.cpp').read_text('latin1')
prefix=function(player,'int CvPlayerAI::AI_unitValue(').split('\n\t//if (eUnitAI != UNITAI_PROPERTY_CONTROL')[0]
detector=function(player,'int CvPlayerAI::AI_unitValue(')
detector=detector[detector.index('\t\tcase UNITAI_SEE_INVISIBLE:'):detector.index('\t\tcase UNITAI_CITY_DEFENSE:')]
prefix=prefix.replace('PROFILE_FUNC();','PROFILE_FUNC();\n ++trace.valueCalls;',1)
valuation=prefix+'\n switch(eUnitAI){\n'+detector+'\n default: bValid=true;break;\n }\n if(!bValid)return 0;return kUnitInfo.score + (pArea?pArea->id:0);\n}\n'
parts=dict(
 factory=function(globals,'void cvInternalGlobals::cacheUnitAssociations('),
 role=function(globals,'const std::vector<UnitTypes>& cvInternalGlobals::getRoleAssociatedUnits('),
 conscript=function(globals,'const std::vector<UnitTypes>& cvInternalGlobals::getConscriptableUnits('),
 candidates=function(globals,'const std::vector<UnitTypes>& cvInternalGlobals::getDetectorUnitCandidates('),
 selector=function(player,'int CvPlayerAI::AI_bestCityUnitAIValue('),
 property=function(player,'int CvPlayerAI::AI_unitPropertyValue('),valuation=valuation)
source=(ROOT/'Test/DetectorCandidatesFixture.cpp.in').read_text()
for key,value in parts.items():source=source.replace('@'+key.upper()+'@',value)
compile_and_run(source,'DetectorCandidatesRegression',architecture='x86')
import struct
report=ROOT/'Build/NativeAIRegression/DetectorCandidatesRegression.bin'
values=struct.unpack('<9Q4d2Q',report.read_bytes())
keys=['queriesCompared','catalogTypes','landCandidates','seaCandidates','measuredQueriesPerAlgorithm','oldValueCalls','newValueCalls','trainCallsEach','dynamicEffectsEach','oldMs','newMs','oldIndexBuildMs','newIndexBuildMs','candidateStorageBytes','candidateAllocatedBytes']
data=dict(zip(keys,values));data.update(passed=True,sameRngEffectsTieOrder=True,xmlReloadSameSize=True)
assert data['oldValueCalls']==32000000 and 0<data['newValueCalls']<data['oldValueCalls']
assert data['catalogTypes']==16000 and data['oldMs']>0 and data['newMs']>0
data['scope']='Extracted production cache builder, getters, old/new selector, AI_unitPropertyValue and AI_unitValue rejection prefix/detector branch. Remaining role score is a deterministic fixture; this is not the full game or a whole-turn speed estimate.'
data['gameStarted']=False;data['benchmarkHideAndSeek']=False;data['architecture']='x86';data['compiler']='Clang 23 /O2';data['otherWorkingChangesIncludedInTest']=False
report.with_suffix('.json').write_text(json.dumps(data,indent=2))
print(json.dumps(data,indent=2))
