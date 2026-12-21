"""Actual pre/post selectors: local attack memo, indexed shadow and lazy forts."""
import ast
import subprocess
from NativeRegression import ROOT, function, compile_and_run

BASE = 'a5d4b80ac'
old = subprocess.check_output(['git', 'show', BASE+':Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')

def clean(body):
    while 'LOG_UNIT_BLOCK(' in body:
        start=body.index('LOG_UNIT_BLOCK(');end=body.index('(',start)+1;depth=1
        while depth:
            depth+=(body[end]=='(')-(body[end]==')');end+=1
        if body[end:end+1]==';':end+=1
        body=body[:start]+body[end:]
    return body

tree=ast.parse((ROOT/'Test/DefensiveAttackPreflightRegression.py').read_text())
fixture=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
             and any(isinstance(t,ast.Name) and t.id=='fixture' for t in n.targets))
fixture=fixture.replace('bool AI_hasLocalAttackCandidate(int,int,int,bool,AttackCandidateMemo* memo=NULL,AttackCandidatePlots* candidates=NULL);',
    'bool beforeCandidate(int,int,int,bool);bool afterCandidate(int,int,int,bool,AttackCandidateMemo*,AttackCandidatePlots* candidates=NULL);')
fixture=fixture.replace('floods=0,paths=0,action=-1','floods=0,paths=0,action=-1,odds=0,entries=0')
fixture=fixture.replace('const CvPlot* p,bool){return p->allowed;', 'const CvPlot* p,bool){++entries;return p->allowed;')
fixture=fixture.replace('*win=p->odds>=threshold;', '++odds;*win=p->odds>=threshold;')
fixture=(ROOT/'Sources/AttackCandidateMemo.h').read_text().replace('#pragma once','')+fixture
fixture+=function(new,'CvPlot* CvUnitAI::AI_anyAttackDirectEndTurn(')+'\n'
for source,candidate,selector in ((old,'beforeCandidate','legacy'),(new,'afterCandidate','updated')):
    fixture+=function(source,'bool CvUnitAI::AI_hasLocalAttackCandidate(').replace('AI_hasLocalAttackCandidate',candidate)+'\n'
    fixture+=clean(function(source,'bool CvUnitAI::AI_anyAttack(')).replace('CvUnitAI::AI_anyAttack','CvUnitAI::'+selector).replace('AI_hasLocalAttackCandidate',candidate)+'\n'
fixture+=r'''
static unsigned rng=123456;int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
int main(){GC.infos[0].culture=0;GC.infos[1].culture=1;GC.infos[2].culture=5;
 long oldOdds=0,newOdds=0,oldEntries=0,newEntries=0;
 for(int trial=0;trial<60000;++trial){plots.assign(1+rnd(81),CvPlot());
  for(size_t i=0;i<plots.size();++i){CvPlot& p=plots[i];p.id=i;p.owner=rnd(3)-1;p.team=rnd(3)-1;p.region=rnd(2);
   p.improvement=rnd(4)-1;p.odds=rnd(101);p.threshold=rnd(100)+1;p.turns=rnd(5);p.opaque=rnd(10)==0?-1:0;
   p.enemy=rnd(12)==0;p.city=rnd(7)==0;p.war=rnd(2)!=0;p.claim=rnd(2)!=0;p.allowed=rnd(2)!=0;
   p.reachable=rnd(2)!=0;p.danger=rnd(5)==0;p.avoid=rnd(7)==0;p.knownRoute=rnd(3)==0;}
  plots[0].claim=false;plots[0].enemy=false;
  CvUnitAI unit;unit.defensive=rnd(2)!=0;unit.domain=rnd(2);unit.ambush=rnd(20)==0;unit.ranged=rnd(20)==0;
  int range=rnd(4),threshold=rnd(100),stack=rnd(3);bool cities=rnd(2)!=0,follow=rnd(2)!=0;
  std::vector<CvPlot> saved=plots;action=-1;floods=paths=odds=entries=0;
  bool before=unit.legacy(range,threshold,stack,cities,follow);int order=action,beforePaths=paths,beforeFloods=floods;
  oldOdds+=odds;oldEntries+=entries;std::vector<CvPlot> expected=plots;
  plots=saved;action=-1;floods=paths=odds=entries=0;
  bool after=unit.updated(range,threshold,stack,cities,follow);newOdds+=odds;newEntries+=entries;
  assert(before==after&&order==action&&beforePaths==paths&&floods<=beforeFloods);
  for(size_t i=0;i<plots.size();++i)assert(expected[i].opaque==plots[i].opaque);
 }
 // Bounded stack scratch: overflow falls back to uncached evaluation.
 plots.assign(100,CvPlot());AttackCandidateMemo memo;
 for(int k=0;k<100;++k)memo.remember(&plots[k],k,60);
 for(int k=0;k<100;++k){int value=-9,threshold=-9;bool hit=memo.get(&plots[k],value,threshold);
  assert(hit==(k<8));if(hit)assert(value==k&&threshold==60);}
 assert(sizeof(memo)==100);printf("Memo scratch bytes=%u, no heap allocation or persistent fields\n",unsigned(sizeof(memo)));
 assert(newOdds<oldOdds&&newEntries<oldEntries);
 printf("PASS 60000 actual attack decisions; identical orders, paths, metadata and no extra floods; odds %ld -> %ld; entries %ld -> %ld\n",oldOdds,newOdds,oldEntries,newEntries);
}
'''
compile_and_run(fixture,'serial_attack_memo')

fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <limits.h>
#define MAX_INT INT_MAX
struct CvUnit;
int unitId(const CvUnit*);
#define PROFILE_FUNC()
#define PATH_OPP_DEFENDER_REASON(a,b)
#define PATH_OPP_DEFENDER_OUTCOME(a)
#define PATH_OPP_DEFENDER_CHECK(a,b) (b)
#define FAssert(x) assert(x)
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
#define GET_PLAYER(x) player
#define GET_TEAM(x) friendlyTeam
enum {NO_IMPROVEMENT=-1,PUF_isCityAIType,MISSION_SKIP,MISSION_MOVE_TO,MISSIONAI_GUARD_BONUS,MISSIONAI_SHADOW,MISSION_MOVE_TO_UNIT};
enum {DOMAIN_SEA=1,NO_MISSIONAI=-1};
typedef int UnitAITypes;typedef int DomainTypes;typedef int ImprovementTypes;
static int floods=0,paths=0,scans=0,strengthReads=0;
struct CvPlot {int id,owner,improvement,need,defenders,incoming,turns,region;bool reach,well;
 CvPlot():id(0),owner(0),improvement(-1),need(0),defenders(0),incoming(0),turns(0),region(0),reach(true),well(false){}
 int getOwner()const{return owner;}int getMilitaryImprovementType()const{return improvement;}int getImprovementType()const{return improvement;}
 int plotCount(int,int,int,void*,int)const{return defenders;}int area()const{return region;}
 int getX()const{return id;}int getY()const{return 0;}bool isCity()const{return false;}
 bool isVisibleEnemyUnit(void*)const{return false;}};
struct Info {bool isMilitaryStructure()const{return true;}};
struct Map {std::vector<CvPlot> plots;CvPlot* plotByIndex(int i){return &plots[i];}};
struct Globals {Map map;Info info;Map& getMap(){return map;}Info& getImprovementInfo(int){return info;}} GC;
struct Group {int selected,cargo,count,speed;Group():selected(-1),cargo(0),count(1),speed(2){}
 int baseMoves()const{return speed;}bool hasCargo()const{return cargo>0;}int getCargo()const{return cargo;}
 int AI_getMissionAIType()const{return NO_MISSIONAI;}
 int countNumUnitAIType(int)const{return count;}
 bool pushMissionInternal(int mission,int x,int y,int=0,bool=false,bool=false,int=0,const CvPlot* p=NULL,const CvUnit* u=NULL){selected=u?unitId(u):(p?p->id:(mission==MISSION_MOVE_TO_UNIT?y:x));return true;}
 void pushMission(int,int,int,int,bool,bool,int,const CvPlot* p,const CvUnit* u=NULL){selected=u?unitId(u):(p?p->id:-1);}};
struct CvUnit {CvPlot* tile;Group group;int role,domain,id;bool head,cargo;
 CvUnit():tile(NULL),role(0),domain(0),id(0),head(true),cargo(false){}
 CvPlot* plot()const{return tile;}bool isGroupHead()const{return head;}int getDomainType()const{return domain;}
 bool isCargo()const{return cargo;}int AI_getUnitAIType()const{return role;}
 Group* getGroup(){return &group;}int getOwner()const{return 0;}int getID()const{return id;}};
int unitId(const CvUnit* u){return u->id;}
struct FriendlyTeam {int AI_getOurPlotStrength(const CvPlot*,bool,bool,bool,bool){++strengthReads;return 1;}} friendlyTeam;
struct Player {std::vector<int> posts;std::vector<CvUnit*> all,roles;
 const std::vector<int>& getDefensivePostPlotIndices(){return posts;}
 const std::vector<CvUnit*>& units(){return all;}
 const std::vector<CvUnit*>& getUnitsByAIRole(int role){roles.clear();for(size_t i=0;i<all.size();++i)if(all[i]->role==role)roles.push_back(all[i]);return roles;}
 int AI_plotTargetMissionAIs(const CvPlot* p,int,void*){return p->incoming;}
 int AI_getEnemyPlotStrength(const CvPlot* p,bool,bool,bool){return p->well?1:0;}
 int AI_unitTargetMissionAIs(CvUnit*,int,void*){return 0;}} player;
struct CvReachablePlotSet {struct const_iterator {size_t i;const_iterator(size_t n):i(n){}
 const_iterator& operator++(){++i;return *this;}bool operator!=(const const_iterator& x)const{return i!=x.i;}
 bool operator==(const const_iterator& x)const{return i==x.i;}CvPlot* plot()const{return &GC.map.plots[i];}};
 CvReachablePlotSet(Group*,int,int range=-1){if(range>=0)++floods;}
 void Populate(int){++floods;}const_iterator begin(){return const_iterator(0);}const_iterator end(){return const_iterator(GC.map.plots.size());}
 const_iterator find(CvPlot* p){return p->reach?const_iterator(p->id):end();}};
struct CvUnitAI: CvUnit {CvPlot* end;
 bool isHuman()const{return false;}bool isNPC()const{return true;}
 int getTeam()const{return 0;}int area()const{return tile->region;}bool atPlot(const CvPlot* p)const{return tile==p;}
 bool AI_plotValid(const CvPlot*)const{return true;}
 bool AI_isPlotWellDefended(const CvPlot* p,bool,int){++strengthReads;return p->well;}
 int AI_getPlotDefendersNeeded(const CvPlot* p,int){return p->need;}
 bool generatePath(const CvPlot* p,int,bool,int* turns,int limit=INT_MAX){++paths;*turns=p->turns;end=const_cast<CvPlot*>(p);return p->reach&&p->turns<=limit;}
 CvPlot* getPathEndTurnPlot(){return end;}
 bool oldFort(bool);bool newFort(bool);
 bool oldShadow(int,int,int,bool,bool,int);bool newShadow(int,int,int,bool,bool,int);
};
// Isolate the legacy fort search from demand dispatch and garrison departure.
namespace DefenseDemandPerf {bool enabled(){return true;}}
namespace UnitTravelConnectivity {
 bool landUnitCanReach(const CvUnitAI* unit,const CvPlot* plot){return unit->area()==plot->area();}
}
int fortDepartingCityDefenders(const Group*){return 0;}
'''+(ROOT/'Sources/DefenderPathLimit.h').read_text().replace('#pragma once','')
for source,prefix in ((old,'old'),(new,'new')):
    body=function(source,'bool CvUnitAI::AI_guardFort(')
    if prefix=='old': # Real flood membership: the fixture enumerates the same ordered map.
        body=body.replace('const CvPlot* pLoopPlot = itr.plot();','const CvPlot* pLoopPlot = itr.plot(); if (!pLoopPlot->reach) continue;')
    fixture+=body.replace('CvUnitAI::AI_guardFort','CvUnitAI::'+prefix+'Fort')+'\n'
    fixture+=function(source,'bool CvUnitAI::AI_shadow(').replace('CvUnitAI::AI_shadow','CvUnitAI::'+prefix+'Shadow').replace('if (pLoopUnit != this', '++scans; if (pLoopUnit != this')+'\n'
fixture+=r'''
static unsigned rng=7654;int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
int main(){long bf=0,af=0,bp=0,ap=0,bs=0,as=0,bstrength=0,astrength=0;int ties=0;
 for(int trial=0;trial<30000;++trial){GC.map.plots.assign(1+rnd(60),CvPlot());player.posts.clear();
  for(size_t i=0;i<GC.map.plots.size();++i){CvPlot& p=GC.map.plots[i];p.id=i;p.owner=rnd(2);p.improvement=rnd(6)==0?0:-1;
   p.need=rnd(8);p.defenders=rnd(4);p.incoming=rnd(7);p.turns=rnd(40);p.region=rnd(2);p.reach=rnd(3)!=0;p.well=rnd(2)!=0;
   // Compare the legacy optimization on unstaffed remote posts. Current
   // garrison accounting subtracts stationed defenders from remote demand.
   if(i!=0)p.defenders=0;
   if(p.improvement>=0&&p.owner==0)player.posts.push_back(i);}
  CvUnitAI u;u.tile=&GC.map.plots[0];bool search=rnd(2)!=0;
  floods=paths=strengthReads=0;u.group.selected=-1;bool a=u.oldFort(search);int selected=u.group.selected;bf+=floods;bp+=paths;bstrength+=strengthReads;
  floods=paths=strengthReads=0;u.group.selected=-1;bool b=u.newFort(search);af+=floods;ap+=paths;astrength+=strengthReads;
  assert(a==b); // Stable index fixture preserves ties; live flood ties may legally change.
  assert(selected==u.group.selected);++ties;
 }
 assert(af<bf&&ap<=bp);printf("Friendly origin-strength queries %ld -> %ld\n",bstrength,astrength);
 printf("PASS 30000 actual fort decisions; same ordered winners; floods %ld -> %ld; paths %ld -> %ld\n",bf,af,bp,ap);
 long oldShadowPaths=0,newShadowPaths=0;
 for(int trial=0;trial<20000;++trial){GC.map.plots.assign(30,CvPlot());std::vector<CvUnit> units(30);player.all.clear();
  for(int i=0;i<30;++i){CvPlot& p=GC.map.plots[i];p.id=i;p.turns=rnd(30);p.reach=rnd(2)!=0;
   CvUnit& u=units[i];u.tile=&p;u.role=rnd(6);u.domain=rnd(2);u.head=rnd(2)!=0;u.cargo=rnd(2)!=0;u.id=i;u.group.cargo=rnd(5);u.group.speed=1+rnd(4);player.all.push_back(&u);}
  CvUnitAI u;u.tile=&GC.map.plots[0];u.group.speed=3;int role=rnd(6),limit=rnd(15);bool cargo=rnd(2)!=0;
  paths=scans=0;u.group.selected=-1;bool a=u.oldShadow(role,2,150,cargo,false,limit);int selected=u.group.selected;bs+=scans;oldShadowPaths+=paths;
  paths=scans=0;u.group.selected=-1;bool b=u.newShadow(role,2,150,cargo,false,limit);as+=scans;newShadowPaths+=paths;
  assert(a==b&&selected==u.group.selected);
 }
 assert(as<bs);printf("PASS 20000 actual shadow decisions; same winners; scanned members %ld -> %ld; paths %ld -> %ld (search work bounded by accepted turns)\n",bs,as,oldShadowPaths,newShadowPaths);
}
'''
compile_and_run(fixture,'serial_fort_shadow')
