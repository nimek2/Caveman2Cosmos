"""Exact defense safety reuse, read-only scope and release diagnostic gating."""
import re
import subprocess
from NativeRegression import ROOT, function, compile_and_run

before=subprocess.check_output(['git','show','e2e3dcd80:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
after=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
old='!exposedToDanger(pLoopPlot, 60, true) && !exposedToDanger(getPathEndTurnPlot(), 60, true)'
new='!exposedToDanger(pLoopPlot, 60, true) && (getPathEndTurnPlot() == pLoopPlot || !exposedToDanger(getPathEndTurnPlot(), 60, true))'
assert old in function(before,'bool CvUnitAI::AI_guardCity(')
assert new in function(after,'bool CvUnitAI::AI_guardCity(')
body=function(after,'bool CvUnitAI::AI_guardCity(')
mark='PlotDangerCacheScope positionDangerCache(getOwner());'
pos=body.index(mark);start=body.rfind('{',0,pos);end=start+1;depth=1
while depth:
    depth+=(body[end]=='{')-(body[end]=='}');end+=1
assert not re.search(r'\b(?:pushMission\w*|joinGroup|mergeIntoGroup|AI_set\w*|kill|move)\s*\(',body[start:end])
def tokens(text):
    return re.findall(r'\w+|[^\s]',re.sub(r'//[^\n]*|/\*.*?\*/','',text,flags=re.S))
assert tokens(body.replace(mark,'').replace(new,old))==tokens(function(before,'bool CvUnitAI::AI_guardCity('))

def ungate(text):
    return re.sub(r'#ifdef _DEBUG\s*(OutputDebugString\([^\n]+\);)\s*#endif',r'\1',text)
oldBroker=subprocess.check_output(['git','show','e2e3dcd80:Sources/CvContractBroker.cpp'],cwd=ROOT).decode('latin1')
newBroker=(ROOT/'Sources/CvContractBroker.cpp').read_text(encoding='latin1')
assert tokens(ungate(newBroker))==tokens(oldBroker)
assert tokens(ungate(function(after,'bool CvUnitAI::AI_heal(')))==tokens(function(before,'bool CvUnitAI::AI_heal('))

fixture=r'''
#include <cassert>
#include <cstdio>
struct Plot {bool danger;};
struct CvUnitAI {Plot* end;int calls;
 bool exposedToDanger(const Plot* p,int odds,bool worst){assert(odds==60&&worst);++calls;return p->danger;}
 Plot* getPathEndTurnPlot(){return end;}
 bool before(Plot* pLoopPlot){return OLD;}
 bool after(Plot* pLoopPlot){return NEW;}
};
int main(){long oldCalls=0,newCalls=0;int cases=0;
 for(int repeat=0;repeat<10000;++repeat)for(int same=0;same<2;++same)
 for(int targetDanger=0;targetDanger<2;++targetDanger)for(int endDanger=0;endDanger<2;++endDanger){
  Plot target={targetDanger!=0},end={endDanger!=0};CvUnitAI u;u.end=same?&target:&end;u.calls=0;
  bool a=u.before(&target);oldCalls+=u.calls;u.calls=0;bool b=u.after(&target);newCalls+=u.calls;
  assert(a==b);++cases;
 }
 assert(newCalls<oldCalls);
 printf("PASS %d actual safety predicates; identical outcomes; danger queries %ld -> %ld\n",cases,oldCalls,newCalls);
}
'''.replace('OLD',old).replace('NEW',new)
compile_and_run(fixture,'serial_guard_safety')
print('PASS: existing city scoring/order unchanged; cache lifetime ends before orders/ejection; broker/heal gameplay tokens unchanged')
