"""Execute actual property construction selectors with deterministic world adapters."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

old = subprocess.check_output(['git', 'show', 'dab41177c:Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture = r'''
#include <map>
#include <vector>
#include <algorithm>
#include <climits>
#include <cassert>
#include <cstdio>
#include "ConstructionPathBound.h"
#include "SubduedAnimalPolicy.h"
#define PROFILE_FUNC()
#define PROFILE(x)
#define MAX_INT INT_MAX
#define nullptr NULL
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
typedef int BuildingTypes;
enum {NO_BUILDING=-1,DOMAIN_LAND=0,DOMAIN_SEA=1,UNITAI_PROPERTY_CONTROL=2,UNITAI_PROPERTY_CONTROL_SEA=3,UNITAI_SUBDUED_ANIMAL=4,MOVE_NO_ENEMY_TERRITORY=1,MOVE_OUR_TERRITORY=2};
struct CvPlot {int id,owner,turns,minimumTurns;bool enemy,reachable;CvPlot():minimumTurns(0){}bool isVisibleEnemyUnit(void*)const{return enemy;}int getOwner()const{return owner;}};
struct CvCity {
 CvPlot tile;int pop;bool built[8],legal[8];int values[8];
 CvPlot* plot(){return &tile;}bool hasBuilding(int b)const{return built[b];}int getPopulation()const{return pop;}
 int AI_buildingValue(int b)const{return values[b];}
 struct fn {struct HasBuilding{int b;HasBuilding(int x):b(x){}bool operator()(const CvCity* c)const{return c->hasBuilding(b);}};
  static HasBuilding hasBuilding(int b){return HasBuilding(b);}};
};
struct Player {std::vector<CvCity*> towns;bool legal[8];int needed[8],count[8];
 const std::vector<CvCity*>& cities()const{return towns;}bool canConstruct(int b,bool,bool,bool)const{return legal[b];}
 int AI_getNumBuildingsNeeded(int b,bool)const{return needed[b];}int getBuildingCount(int b)const{return count[b];}
} player;
#define GET_PLAYER(x) ::player
namespace algo {template<class V,class F> int count_if(const V& v,F f){return std::count_if(v.begin(),v.end(),f);}}
struct Info {std::vector<int> buildings;int getNumBuildings()const{return buildings.size();}int getBuildings(int i)const{return buildings[i];}};
struct Game {int roll;int getSorenRandNum(int,const char*)const{return roll;}};
struct Globals {Game game;const Game& getGame()const{return game;}} GC;
struct Group {};
struct CvUnitAI;
bool doctrineBuildings[8]={false};int doctrineScores[8]={0};
namespace DoctrinePromotions {
 bool isFoundation(int b){return b>=0&&b<8&&doctrineBuildings[b];}
 int foundingValue(const CvUnitAI&,int b){return doctrineScores[b];}
}
struct CityConstruct {CvPlot* plot;int building;CityConstruct(CvPlot* p,int b):plot(p),building(b){}
 bool operator<(const CityConstruct& x)const{return plot!=x.plot?plot<x.plot:building<x.building;}};
typedef std::map<CityConstruct,CvUnitAI*> CityConstructMap;
static CityConstructMap planned;static int floods=0,paths=0,orders=0;
CityConstructMap getConstructBuildings(const Player&,const Group*){++orders;return planned;}
int getDecayedConstructProbability(int base,int rate,int n){while(n-->0)base=base*rate/100;return base;}
struct CvReachablePlotSet {Group* group;bool ready;CvReachablePlotSet(Group* g,int,int range):group(g),ready(range>=0){if(ready)++floods;}
 void Populate(int){ready=true;++floods;}int find(CvPlot* p)const{assert(ready);return p->reachable?0:1;}int end()const{return 1;}};
typedef Player CvPlayerAI;
struct CvUnitAI {
 Info info;Info* m_pUnitInfo;int role,domain;bool local;CvPlot* location;CvPlot* end;Group group;
 CvUnitAI():m_pUnitInfo(&info){}int getOwner()const{return 0;}int AI_getUnitAIType()const{return role;}int getDomainType()const{return domain;}
 Group* getGroup(){return &group;}CvPlot* plot()const{return location;}
 bool canConstruct(CvPlot* p,int b)const{for(size_t i=0;i<player.towns.size();++i)if(player.towns[i]->plot()==p)return player.towns[i]->legal[b]&&!player.towns[i]->built[b];return false;}
 bool generatePath(CvPlot* p,int,bool,int* turns=NULL,int limit=MAX_INT){++paths;end=p;if(turns)*turns=p->turns;return p->reachable&&p->turns<=limit;}
 CvPlot* getPathEndTurnPlot(){return end;}
 int legacy(int,int,int,int,bool,CvPlot*&,CvPlot*&,CvUnitAI*&,BuildingTypes&);
 int updated(int,int,int,int,bool,CvPlot*&,CvPlot*&,CvUnitAI*&,BuildingTypes&,bool doctrinesOnly=false);
};
bool propertyControllerConstructsLocally(const CvUnitAI* u){return u->local;}
namespace ContractTravel {
 bool mayArrive(const CvUnitAI* u,const CvPlot* p,int turns){return u->domain!=DOMAIN_LAND||p->minimumTurns<=turns;}
}
'''
for source, name in ((old,'legacy'), (new,'updated')):
    body = function(source, 'int CvUnitAI::getBestConstructValue(')
    body = body.replace('CvUnitAI::getBestConstructValue','CvUnitAI::'+name).replace('stdext::hash_map','std::map')
    fixture += body+'\n'
fixture += r'''
static unsigned state=37;int rnd(int n){state=state*1664525U+1013904223U;return (state>>8)%n;}
int main(){long beforeFlood=0,afterFlood=0,beforePaths=0,afterPaths=0;int cases=0;
 for(int trial=0;trial<18000;++trial){
  std::vector<CvCity> cities(1+rnd(20));player.towns.clear();planned.clear();
  for(size_t i=0;i<cities.size();++i){CvCity& c=cities[i];c.tile.id=i;c.tile.owner=rnd(2);c.tile.turns=rnd(25);c.tile.enemy=rnd(20)==0;c.tile.reachable=rnd(4)!=0;c.pop=1+rnd(80);
   for(int b=0;b<8;++b){c.built[b]=rnd(3)==0;c.legal[b]=rnd(4)!=0;c.values[b]=rnd(150)-20;}player.towns.push_back(&c);}
  for(int b=0;b<8;++b){player.legal[b]=rnd(4)!=0;player.needed[b]=rnd(5);player.count[b]=rnd(5);}
  CvUnitAI u,reserved;u.location=cities[0].plot();reserved.location=cities.back().plot();u.domain=rnd(2);u.role=rnd(3)?UNITAI_PROPERTY_CONTROL:0;u.local=rnd(2)!=0;
  for(int b=0;b<8;++b)if(rnd(2))u.info.buildings.push_back(b);
  for(size_t i=0;i<cities.size();++i)for(int b=0;b<8;++b)if(rnd(30)==0)planned[CityConstruct(cities[i].plot(),b)]=&reserved;
  int maxCount=rnd(12),single=rnd(8),decay=rnd(2)?0:50,threshold=rnd(80);bool same=rnd(2)!=0;GC.game.roll=rnd(100);
  CvPlot *ac=NULL,*ap=NULL,*bc=NULL,*bp=NULL;CvUnitAI *au=NULL,*bu=NULL;int ab=-1,bb=-1;
  floods=paths=orders=0;int resultBefore=u.legacy(maxCount,single,decay,threshold,same,ac,ap,au,ab);beforeFlood+=floods;beforePaths+=paths;
  floods=paths=orders=0;int resultAfter=u.updated(maxCount,single,decay,threshold,same,bc,bp,bu,bb);afterFlood+=floods;afterPaths+=paths;
  assert(resultBefore==resultAfter&&ac==bc&&ap==bp&&au==bu&&ab==bb);++cases;
 }
 printf("PASS %d actual selectors: values, legality, reservations, RNG gates, local/remote, property/other roles, same-value policy; floods %ld -> %ld; paths %ld -> %ld\n",cases,beforeFlood,afterFlood,beforePaths,afterPaths);
}
'''
if __name__=='__main__':
    compile_and_run(fixture,'property_construct_path')
