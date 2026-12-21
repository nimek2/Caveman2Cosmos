"""A proven-empty worker search must preserve shared reachable-cache warming."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

def prefix(text):
    body = function(text, 'bool CvWorkerService::ImproveBonus(')
    flood = body.index('\tCvReachablePlotSet plotSet(')
    stop = body.find('\tif (!hasCandidate) return false;')
    end = body.index('\n\tfor (CvReachablePlotSet::const_iterator')
    return body[min(flood, stop) if stop >= 0 else flood:end]

old = subprocess.check_output(['git','show','e98f8d094:Sources/CvWorkerService.cpp'],cwd=ROOT).decode('latin1')
bad = subprocess.check_output(['git','show','ea4cfb558:Sources/CvWorkerService.cpp'],cwd=ROOT).decode('latin1')
current = (ROOT/'Sources/CvWorkerService.cpp').read_text('latin1')
# Reuse the existing independent cache/RNG sequence model and its workloads.
source = (ROOT/'Test/PillageCacheSequenceRegression.py').read_text()
start = source.index("fixture = r'''")+len("fixture = r'''")
end = source.index("'''",start)
fixture = source[start:end].replace('CvReachablePlotSet(int,int,int range=-1)',
    'CvReachablePlotSet(int,int,int range=-1,bool cacheable=true,int border=-1)')
fixture = fixture.replace('#include <hash_map>', '#include <unordered_map>').replace('stdext::hash_map', 'std::unordered_map')
for name,text in [('legacy',old),('rejected',bad),('updated',current)]:
    fixture += '\nbool CvUnitAI::%s(int allowedMovementTurns,int){\nCvUnitAI* unit=this; const int iBasePathFlags=0,maxDistanceFromBorder=-1,searchRange=AI_searchRange(allowedMovementTurns);bool hasCandidate=false;\n%s\nreturn false;\n}\n'%(name,prefix(text))
start = source.index("fixture += r'''")+len("fixture += r'''")
end = source.index("'''",start)
fixture += source[start:end].replace('pillage-prefix/cache/RNG','worker-prefix/cache/RNG')
fixture = fixture.replace('cache.clear();cachedRange=-1;', 'Map().swap(cache);cachedRange=-1;')
if __name__ == '__main__':
    compile_and_run(fixture,'worker_bonus_cache_sequence')
