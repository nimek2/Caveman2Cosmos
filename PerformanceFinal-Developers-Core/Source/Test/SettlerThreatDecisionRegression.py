"""Execute the actual settler danger branch: issuing SKIP must end the decision."""
import subprocess,sys
from NativeRegression import ROOT,function,compile_and_run
BASE='33a2f743d'
after=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
before=subprocess.check_output(['git','show',BASE+':Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
def block(text):
 f=function(text,'void CvUnitAI::AI_settleMove(')
 a=f.index('if (iDanger > 0)');return function(f[a:],'if (iDanger > 0)')
a,b=block(before),block(after)
# Later overseas-site fixes intentionally changed the rest of this function.
# Keep the original broken branch as the behavioral control, but assert that
# this merge preserves the rest of the latest tested Performance selector.
stable=subprocess.check_output(['git','show','e9ee87bcf:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
assert function(stable,'void CvUnitAI::AI_settleMove(').replace(block(stable),'DANGER')==function(after,'void CvUnitAI::AI_settleMove(').replace(b,'DANGER')
fixture=r"""
#include <cassert>
#include <cstdio>
#define MISSION_SKIP 1
struct Plot{int owner;int getOwner(){return owner;}};
struct Group{bool defend;int skips;bool canDefend(){return defend;}void pushMission(int m){assert(m==MISSION_SKIP);++skips;}};
struct Player{bool visible;bool AI_getVisiblePlotDanger(Plot*,int,bool,Group*,int){return visible;}}player;
#define GET_PLAYER(x) player
struct CvWString{static const wchar_t* format(const wchar_t*,...){return L"";}};
void SendLog(const char*,const wchar_t*){}
struct Unit{Plot p;Group g;bool retreat,safety;int continued,retreats,safeties;
 Plot* plot(){return &p;}Group* getGroup(){return &g;}int getOwner(){return 7;}
 bool AI_retreatToCity(){++retreats;return retreat;}bool AI_safety(){++safeties;return safety;}
 void old(int iDanger){OLD;++continued;}void current(int iDanger){NEW;++continued;}
};
int main(){int cases=0,oldWrong=0,newWrong=0;
 for(int repeat=0;repeat<200;++repeat)for(int danger=0;danger<5;++danger)
 for(int defend=0;defend<2;++defend)for(int own=0;own<2;++own)for(int visible=0;visible<2;++visible)
 for(int retreat=0;retreat<2;++retreat)for(int safety=0;safety<2;++safety){
 Unit a;a.p.owner=own?7:2;a.g.defend=defend!=0;a.g.skips=0;a.retreat=retreat!=0;a.safety=safety!=0;a.continued=a.retreats=a.safeties=0;Unit b=a;player.visible=visible!=0;
 const bool handled=danger>0&&((!defend&&(own||danger>2))||visible);
 a.old(danger);b.current(danger);oldWrong+=(a.continued!=(handled?0:1));newWrong+=(b.continued!=(handled?0:1));
 assert(a.g.skips==b.g.skips&&a.retreats==b.retreats&&a.safeties==b.safeties);++cases;
 }
 assert(oldWrong>0);assert(EXPECT?newWrong==0:newWrong==oldWrong);
 printf("PASS %d actual settler danger decisions; illegal post-SKIP fallthrough %d -> %d; safety/retreat/skip choices unchanged\n",cases,oldWrong,newWrong);
}
""".replace('OLD',a).replace('NEW',b).replace('EXPECT','0' if '--reproduce' in sys.argv else '1')
compile_and_run(fixture,'SettlerThreatDecisionRegression')
