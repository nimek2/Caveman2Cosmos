"""Replay actual spawn enumerations across changing rules using retained storage."""
from NativeRegression import ROOT,function
source=(ROOT/'Sources/CvGame.cpp').read_text(encoding='utf-8')
body=function(source,'void CvGame::doSpawns(')
assert body.index('std::vector<CvPlot*> validPlots;')<body.index('for (int j = 0;')<body.index('validPlots.erase(validPlots.begin(), validPlots.end());')<body.index('enumSpawnPlots(spawnInfo, &validPlots);')
test=(ROOT/'Test/SpawnFilterRegression.py').read_text(encoding='utf-8')
test=test.replace('int main(){long oldReads=', 'struct ShuffleRand{unsigned& state;ShuffleRand(unsigned& s):state(s){}int operator()(int n){state=state*1664525U+1013904223U;return (state>>8)%n;}};\nint main(){std::vector<CvPlot*> reused;int freshAllocated=0,reusedGrew=0;long oldReads=',1)
test=test.replace('std::vector<CvPlot*> before,after;', 'std::vector<CvPlot*> before;std::vector<CvPlot*>& after=reused;after.erase(after.begin(),after.end());size_t previousCapacity=after.capacity();',1)
test=test.replace('assert(before==after);', 'assert(before==after);if(!before.empty())++freshAllocated;if(after.capacity()>previousCapacity)++reusedGrew;unsigned a=trial+433,b=a;ShuffleRand ra(a),rb(b);std::random_shuffle(before.begin(),before.end(),ra);std::random_shuffle(after.begin(),after.end(),rb);assert(a==b&&before==after);',1)
test=test.replace('assert(newReads<oldReads&&newVisibility==oldVisibility);','assert(newReads<oldReads&&newVisibility==oldVisibility&&reusedGrew<freshAllocated);printf("PASS 30000 repeated rule enumerations: identical candidates, shuffle destinations and RNG; allocation-requiring rules %d -> %d.\\n",freshAllocated,reusedGrew);',1)
test=test.replace("'spawn_filter_order'","'spawn_vector_reuse'",1)
exec(compile(test,str(ROOT/'Test/SpawnFilterRegression.py'),'exec'))
