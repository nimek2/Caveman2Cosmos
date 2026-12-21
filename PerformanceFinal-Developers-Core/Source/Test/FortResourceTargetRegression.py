"""Execute the actual fort selector: resources belong to the candidate fort."""
from NativeRegression import ROOT, function, compile_and_run
import subprocess

body=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),'bool CvUnitAI::AI_claimForts(')
# The performance branch expresses the identical resource predicate as a
# filtered range. Adapt that range spelling for the small native fixture.
import re
before = function(subprocess.check_output(['git', 'show', 'e760eb783:Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1'),
                  'bool CvUnitAI::AI_claimForts(')
before = re.sub(r'pLoopPlot->adjacent\(\)\s*\| filtered\(CvPlot::fn::getBonusType\(getTeam\(\)\) != NO_BONUS\)\)\s*\{',
                'pLoopPlot->adjacent()) { if (pAdjacentPlot->getBonusType(getTeam()) == NO_BONUS) continue;', before)
before = before.replace('::AI_claimForts(', '::before(')
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define AI_PERF_SCOPE(x)
#define AI_PERF_COUNT(x,y)
#define FAssert(x) assert(x)
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
enum {NO_IMPROVEMENT=-1,NO_BONUS=-1,NO_PLAYER=-1,MISSIONAI_CLAIM_TERRITORY,MISSION_CLAIM_TERRITORY,MISSION_MOVE_TO};
struct CvPlot {int id,improvement,owner,region,turns;bool resource,claim,defended,reserved,reachable,safe;std::vector<const CvPlot*> near;
 int getMilitaryImprovementType()const{return improvement;}int getImprovementType()const{return improvement;}int getOwner()const{return owner;}int getTeam()const{return owner;}int area()const{return region;}
 const std::vector<const CvPlot*>& adjacent()const{return near;}int getBonusType(int)const{return resource?0:NO_BONUS;}
 int getX()const{return id;}int getY()const{return 0;}
};
namespace UnitTravelConnectivity {bool landUnitCanReach(const void*,const CvPlot* p){return p->region==0;}}
struct Info {int getCulture()const{return 1;}};struct Globals {Info info;const Info& getImprovementInfo(int)const{return info;}} GC;
struct Player {int AI_plotTargetMissionAIs(const CvPlot* p,int,const void*,int)const{return p->reserved?1:0;}} player;
#define GET_PLAYER(x) player
struct Group {int target;void pushMission(int,int,int,int,bool,bool,int,const CvPlot*){}bool pushMissionInternal(int,int x,int,int,bool,bool,int,const CvPlot*){target=x;return true;}};
struct CvReachablePlotSet {std::vector<CvPlot*> entries;struct const_iterator {const CvReachablePlotSet* s;size_t i;
 const_iterator(const CvReachablePlotSet* p,size_t n):s(p),i(n){}bool operator!=(const const_iterator& o)const{return i!=o.i;}void operator++(){++i;}const CvPlot* plot()const{return s->entries[i];}};
 const_iterator begin()const{return const_iterator(this,0);}const_iterator end()const{return const_iterator(this,entries.size());}};
struct CvUnitAI {CvPlot* here;const CvPlot* endpoint;Group group;int paths;
 CvUnitAI():here(NULL),endpoint(NULL),paths(0){}CvPlot* plot()const{return here;}int getOwner()const{return 0;}int getTeam()const{return 0;}int area()const{return 0;}Group* getGroup(){return &group;}
 bool potentialWarAction(const CvPlot* p)const{return p->owner==1;}bool canClaimTerritory(const CvPlot* p)const{return p->claim;}
 bool AI_isPlotWellDefended(const CvPlot* p,bool,int)const{return p->defended;}bool exposedToDanger(const CvPlot* p,int)const{return !p->safe;}
 bool generatePath(const CvPlot* p,int,bool,int* turns,int max){++paths;*turns=p->turns;endpoint=p;return p->reachable&&p->turns<=max;}
 const CvPlot* getPathEndTurnPlot()const{return endpoint;}bool atPlot(const CvPlot* p)const{return p==here;}bool isEnemy(int)const{return true;}
 bool AI_claimForts(CvReachablePlotSet*,int,int);
 bool before(CvReachablePlotSet*,int,int);
};
'''+before+body+r'''
unsigned seed=327;unsigned rnd(unsigned n){seed=1664525U*seed+1013904223U;return (seed>>8)%n;}
int main(){int cases=0;long oldPaths=0,newPaths=0;for(int trial=0;trial<30000;++trial){CvUnitAI u;CvPlot origin,forts[8],resources[32];CvReachablePlotSet set;u.here=&origin;u.group.target=-1;
 int best=0,expected=-1;for(int i=0;i<8;++i){CvPlot& p=forts[i];p.id=i;p.improvement=(rnd(8)==0)?-1:0;p.owner=rnd(3)-1;p.region=rnd(5)==0?1:0;p.turns=rnd(6);p.claim=rnd(8)!=0;p.defended=rnd(9)==0;p.reserved=rnd(7)==0;p.reachable=rnd(6)!=0;p.safe=true;int score=1000;
  for(int j=0;j<4;++j){CvPlot& r=resources[i*4+j];r.resource=rnd(3)==0;p.near.push_back(&r);if(r.resource)score*=2;}
  score/=p.turns+1;set.entries.push_back(&p);
  if(p.improvement!=-1&&p.region==0&&(p.owner==1||p.owner==-1)&&p.claim&&!p.defended&&!p.reserved&&p.reachable&&p.turns<=4&&score>best){best=score;expected=i;}
 }
 CvUnitAI old=u;const bool prior=old.before(&set,0,4);
 bool result=u.AI_claimForts(&set,0,4);assert(result==prior&&result==(expected!=-1));
 assert(u.group.target==old.group.target&&u.group.target==expected);
 assert(u.paths<=old.paths);oldPaths+=old.paths;newPaths+=u.paths;
 // Changing resources at the unit's origin cannot change candidate ranking.
 u.group.target=-1;origin.near=forts[0].near;assert(u.AI_claimForts(&set,0,4)==result);assert(u.group.target==expected);++cases;
 }assert(newPaths<oldPaths);printf("PASS %d unchanged fort choices; native path calls %ld -> %ld\n",cases,oldPaths,newPaths);}
'''
compile_and_run(fixture,'FortResourceTargetRegression')
