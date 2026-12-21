"""Retreat must execute the same danger flags used to select its winning path."""
import subprocess,sys,re
from NativeRegression import ROOT,function,compile_and_run
BASE='33a2f743d'
before=subprocess.check_output(['git','show',BASE+':Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
after=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
def block(text):
 f=function(text,'bool CvUnitAI::AI_retreatToCity(');a=f.rindex('if (pBestPlot != NULL)');return function(f[a:],'if (pBestPlot != NULL)')
a,b=block(before),block(after)
# Independent existing dispatch contract: passes0/1 are cautious,2/3 permissive.
f=function(after,'bool CvUnitAI::AI_retreatToCity(')
assert 'iPass > 1' in f and 'iPass>1?permissiveView:cautiousView' in f
fixture=r"""
#include <cassert>
#include <cstdio>
#define NULL 0
#define MOVE_IGNORE_DANGER 4
#define MISSION_MOVE_TO 3
#define FAssert(x) assert(x)
struct Plot{int x,y;int getX(){return x;}int getY(){return y;}};
namespace NavalCommitment {enum {REFUGE};}
struct Group{int flags;bool result;bool pushMissionInternal(int m,int x,int y,int f){assert(m==MISSION_MOVE_TO&&x==8&&y==9);flags=f;return result;}};
struct Unit{Group g;Group* getGroup(){return &g;}bool atPlot(Plot*){return false;}
 void AI_rememberNavalCommitment(int,const Plot*,int){}
 bool old(Plot* pBestPlot,int iPass){OLD;return false;}
 bool current(Plot* pBestPlot,int iPass){const Plot* refuge=pBestPlot;NEW;return false;}
};
int main(){int oldWrong=0,newWrong=0,cases=0;Plot p={8,9};
 for(int r=0;r<10000;++r)for(int pass=0;pass<4;++pass)for(int success=0;success<2;++success){
 Unit a;a.g.flags=-1;a.g.result=success!=0;Unit b=a;
 bool x=a.old(&p,pass),y=b.current(&p,pass);assert(x==y&&y==b.g.result);
 int selected=pass>1?MOVE_IGNORE_DANGER:0;oldWrong+=(a.g.flags!=selected);newWrong+=(b.g.flags!=selected);++cases;
 }
 assert(oldWrong==20000);assert(EXPECT?newWrong==0:newWrong==oldWrong);
 printf("PASS %d actual retreat mission branches; selected/issued flag mismatches %d -> %d; command results preserved\n",cases,oldWrong,newWrong);
}
""".replace('OLD',a).replace('NEW',b).replace('EXPECT','0' if '--reproduce' in sys.argv else '1')
compile_and_run(fixture,'RetreatMissionFlagsRegression')
