"""Production index/iteration + player prechecks, calibrated with Sunlight data.

No local trainability is invented: local conditions, the player tail and city
hash-map maintenance are excluded from timing. This is not a game benchmark.
"""
import hashlib,json,struct,subprocess
from NativeRegression import ROOT,function,compile_and_run

d=json.loads((ROOT/'Test/fixtures/SunlightTrainableUnits.json').read_text())
p=(ROOT/'Sources/CvPlayer.cpp').read_text('latin1')
prefix=function(p,'bool CvPlayer::canTrain(')
prefix=prefix[:prefix.index('\n\tif (kUnit.getStateReligion()')]+'\n return true;\n}\n'
prefix=prefix.replace('CvPlayer::canTrain(', 'CvPlayer::canTrainPrefix(',1)
lines=['GC.units.resize(%d);GC.game.ever.resize(%d);'%(len(d['units']),len(d['units'])),'GC.game.era=%d;'%d['startEra']]
for i,u in enumerate(d['units']):
    tech,obsolete,cost,era,world,ever,extras=u
    lines.append('GC.units[%d]=Unit{%d,%d,%d,%d,%s,{%s}};GC.game.ever[%d]=%s;'%(i,tech,obsolete,cost,era,str(world).lower(),','.join(map(str,extras)),i,str(ever).lower()))
for tid,hexmask in d['teams'].items():
    bits=''.join(format(x,'08b') for x in bytes.fromhex(hexmask))[:len(d['techNames'])]
    lines.append('teams[%s].tech={%s};'%(tid,','.join(bits)))
for owner,team,cities in d['players']:lines.append('players.push_back(CvPlayer{%d,%d,%d});'%(owner,team,cities))

def plain(path):return '\n'.join(s for s in path.read_text().splitlines() if not s.startswith(('#include','#pragma once')))
city=(ROOT/'Sources/CvCity.cpp').read_text('latin1')
old=subprocess.check_output(['git','show','b646a9ed9:Sources/CvCity.cpp'],cwd=ROOT).decode('latin1')
def loop(text):
    body=function(function(text,'void CvCity::populateCanTrainCache('),'\t\tfor (int iI = 0; iI < numUnitInfos; iI++)')
    body=body.replace('if (canTrain((UnitTypes)iI))','if (Count) ++visits;\n if (canTrain((UnitTypes)iI))',1)
    body=body.replace('m_canTrainCacheUnits[(UnitTypes)iI] = true;', 'hash = hash * 31 + iI + 1;',1).replace('iCount++;','')
    return body
source=(ROOT/'Test/SunlightTrainableUnitFixture.cpp.in').read_text()
for key,value in dict(PREFIX=prefix,INPUTS='\n'.join(lines),HEADER=plain(ROOT/'Sources/TrainableUnitIndex.h'),IMPLEMENTATION=plain(ROOT/'Sources/TrainableUnitIndex.inl'),OLD_LOOP=loop(old),NEW_LOOP=loop(city)).items():
    source=source.replace('@'+key+'@',value)
compile_and_run(source,'SunlightTrainableUnitBenchmark',architecture='x86')
raw=(ROOT/'Build/NativeAIRegression/SunlightTrainableUnitBenchmark.bin').read_bytes()
counts=struct.unpack_from('<7Q',raw);times=struct.unpack_from('<5d',raw,7*8)
result=dict(zip(['cities','unitTypes','teamsWithCities','visitsBefore','visitsAfter','pairChecks','sweepsPerBatch'],counts))
result.update(zip(['batchMsBefore','batchMsAfter','coldSweepMsBefore','coldSweepMsAfter','indexBuildMs'],times))
assert result['cities']==d['expected']['cities'] and result['visitsBefore']==d['expected']['visits'] and result['visitsAfter']==d['expected']['candidatesWithCost']
result.update(passed=True,gameStarted=False,saveSha256=d['provenance']['saveSha256'],scope='Sunlight-derived counts/technologies/XML; actual production index, snapshot lifetime guards and old/new cache iteration, with extracted player prechecks. Hash-map writes, local eligibility and later player conditions excluded. canEverTrain outcome precomputed from actual XML/options; its repeated implementation cost excluded. No full trainability, full-cache or game-state/timing claim.',timing='x86 Clang 23 /O2, median of nine alternating batches. Each batch has 50 sweeps (one scan per actual city per sweep). AFTER times include initial construction of all 37 rows once. Cold sweep includes all row construction. Work counted separately.')
(ROOT/'Build/NativeAIRegression/SunlightTrainableUnitBenchmark.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
