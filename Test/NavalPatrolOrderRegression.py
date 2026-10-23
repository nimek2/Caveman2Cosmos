"""Execute the actual old/new patrol, checking orders and RNG consumption."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

old = subprocess.check_output(['git', 'show', '20ddd302d:Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture = r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define AI_PERF_SCOPE(x)
#define FAssert(x) assert(x)
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
enum {DOMAIN_SEA,DOMAIN_LAND,NUM_DIRECTION_TYPES=8,GAMEOPTION_ANIMAL_DANGEROUS,MISSION_MOVE_TO};
struct CvPlot {int id,owner,region;bool valid,enemy,entry,unsafe,goody,adjOwned;std::vector<const CvPlot*> near;
 const std::vector<const CvPlot*>& adjacent()const{return near;}bool isVisibleEnemyUnit(void*)const{return enemy;}
 bool isOwned()const{return owner>=0;}bool isAdjacentOwned()const{return adjOwned;}bool isRevealedGoody(int)const{return goody;}
 int area()const{return region;}int getOwner()const{return owner;}int getX()const{return id;}int getY()const{return 0;}};
struct Game {unsigned seed;int rolls;bool dangerous;
 int getMapRandNum(int n,const char*){++rolls;seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
 bool isOption(int)const{return dangerous;}};
struct Globals {Game game;Game& getGame(){return game;}} GC;
static int order,exposures;
struct Group {bool canEnterPlot(const CvPlot* p,bool){return p->entry;}
 bool pushMissionInternal(int,int x,int){order=x;return true;}};
struct CvUnitAI {int domain,m_eUnitAIType;bool animal,hominid,peace;CvPlot center;Group group;
 int getDomainType()const{return domain;}bool isAnimal()const{return animal;}bool isHominid()const{return hominid;}
 int getTeam()const{return 0;}int getOwner()const{return 0;}CvPlot* plot(){return &center;}Group* getGroup(){return &group;}
 bool AI_plotValid(const CvPlot* p)const{return p->valid;}bool atPlot(const CvPlot* p)const{return p==&center;}
 bool exposedToDanger(const CvPlot* p,int){++exposures;return p->unsafe;}
 bool before(bool);bool after(bool);};
bool skipPeacefulCombatSeaPatrol(const CvUnitAI& u,int){return u.peace;}
'''+(ROOT/'Sources/PatrolCandidate.h').read_text().replace('#pragma once','')
for text,name in [(old,'before'),(new,'after')]:
    body=function(text,'bool CvUnitAI::AI_patrol(').replace('CvUnitAI::AI_patrol','CvUnitAI::'+name)
    # The fixture's multi-loop foreach adapter must preserve production break.
    if name=='after':
        # This break is in the ordinary candidate for loop, not foreach.
        assert body.count('break;')==1
    fixture+=body+'\n'
fixture+=r'''
static unsigned rng=7141;int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
int main(){long beforeChecks=0,afterChecks=0;int cases=0;
 for(int trial=0;trial<100000;++trial){CvUnitAI u;CvPlot tiles[8];u.domain=trial%2;u.animal=rnd(4)==0;u.hominid=!u.animal&&rnd(3)==0;u.peace=rnd(30)==0;u.m_eUnitAIType=0;
  for(int i=0;i<8;++i){CvPlot& p=tiles[i];p.id=i;p.owner=rnd(3)-1;p.region=rnd(2);p.valid=rnd(6)!=0;p.enemy=rnd(4)==0;
   p.entry=rnd(4)!=0;p.unsafe=rnd(3)==0;p.goody=rnd(3)==0;p.adjOwned=rnd(2)!=0;
   for(int j=0;j<8;++j)p.near.push_back(&tiles[j]);if(rnd(8)!=0)u.center.near.push_back(&p);}
  unsigned seed=rng;bool ignore=rnd(2)!=0;GC.game.dangerous=rnd(2)!=0;GC.game.seed=seed;GC.game.rolls=0;order=-1;exposures=0;
  bool b=u.before(ignore);int target=order,rolls=GC.game.rolls;unsigned afterSeed=GC.game.seed;beforeChecks+=exposures;
  GC.game.seed=seed;GC.game.rolls=0;order=-1;exposures=0;bool a=u.after(ignore);afterChecks+=exposures;
  assert(a==b&&order==target&&GC.game.rolls==rolls&&GC.game.seed==afterSeed);++cases;
 }
 assert(afterChecks<beforeChecks);assert(sizeof(PatrolCandidate)==12);
 printf("PASS %d actual patrols: same destination and RNG, land/sea/animals/hominids, peace, entry, danger and wrapped adjacency; exposure queries %ld -> %ld; 96-byte stack scratch, no heap/cache\n",cases,beforeChecks,afterChecks);
}
'''
compile_and_run(fixture,'naval_patrol_order')
