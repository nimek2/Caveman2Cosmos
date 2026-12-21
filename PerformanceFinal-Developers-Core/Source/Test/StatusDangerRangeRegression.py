"""A status's tactical radius is tiles, never raw spent movement points."""
import subprocess,re
from NativeRegression import ROOT,function,compile_and_run
sig='bool CvUnitAI::AI_selectStatus('
a=function(subprocess.check_output(['git','show','aa231cb26:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1'),sig)
b=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),sig)
changes=[('int iRange = visibilityRange(plot()) + getMoves();','const int iRange = visibilityRange(plot()) + baseMoves();'),('int iRange = pUnit->visibilityRange(plot()) + pUnit->getMoves();','const int iRange = pUnit->visibilityRange(plot()) + pUnit->baseMoves();')]
expected=a
for old,new in changes:assert expected.count(old)==1;expected=expected.replace(old,new,1)
assert expected==b,'Other status decisions and actual danger/visibility checks must remain'
expressions=re.findall(r'const int iRange = ([^;]+);',b)
assert len(expressions)==2 and all('baseMoves()'in x and 'getMoves()'not in x for x in expressions)
fixture=r'''
#include <cassert>
#include <cstdio>
struct Plot{};
struct Unit{int sight,moves,spent;Plot tile;
 const Plot*plot()const{return &tile;}int visibilityRange(const Plot*)const{return sight;}
 int baseMoves()const{return moves;}int getMoves()const{return spent;}
 int stackRadius(){return STACK;}
 int memberRadius(Unit*pUnit){return MEMBER;}
};
int main(){long n=0,oldWide=0,newWide=0;for(int sight=0;sight<=6;++sight)for(int movement=0;movement<=40;++movement)for(int spent=0;spent<=movement*100;++spent){
 Unit leader,target;leader.sight=6;leader.moves=11;leader.spent=1700;target.sight=sight;target.moves=movement;target.spent=spent;
 assert(target.stackRadius()==sight+movement);assert(leader.memberRadius(&target)==sight+movement);
 if(sight+spent>128)++oldWide;if(target.stackRadius()>128)++newWide;++n;
 }
 assert(oldWide>0&&newWide==0);printf("PASS %ld actual radius expressions: fresh/part-moved/exhausted land, sea or air numeric ranges; raw spent points cannot inflate range; old >128=%ld new=%ld; no skipped danger/visibility checks\n",n,oldWide,newWide);
}
'''.replace('STACK',expressions[0]).replace('MEMBER',expressions[1])
compile_and_run(fixture,'status_danger_range')
