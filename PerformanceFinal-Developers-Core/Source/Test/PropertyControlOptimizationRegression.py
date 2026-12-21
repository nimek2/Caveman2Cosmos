"""Native checks of generic property-control capabilities and search policies."""
import re
import subprocess
from NativeRegression import ROOT, function, compile_and_run

BASE='1285cea7e296accc297c8b08f0d64b9067dba5c4'
cpp=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
old=subprocess.check_output(['git','show',BASE+':Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
def foreach(text):
    count=[0]
    def sub(m):
        count[0]+=1;typ,name,values=m.groups();i='sourceIndex%d'%count[0]
        return 'for(size_t %s=0;%s<(%s).size();++%s){%s %s=(%s)[%s];'%(i,i,values,i,typ,name,values,i)
    return re.sub(r'foreach_\(((?:const )?.+?) (\w+), (.+)\)\s*\{',sub,text)

source=r'''
#include <vector>
#include <map>
#include <algorithm>
#include <cassert>
#include <cstdio>
typedef int PropertyTypes;typedef int PromotionTypes;typedef int PromotionLineTypes;
enum {NO_PROPERTY=-1,NO_PROMOTIONLINE=-1,PROPERTYSOURCE_CONSTANT=1,GAMEOBJECT_CITY=2};
struct CvGameObject{int factor;};
struct CvPropertySource{int property,type,object,amount;int getProperty()const{return property;}int getType()const{return type;}int getObjectType()const{return object;}};
static unsigned visits=0;
struct CvPropertySourceConstant:CvPropertySource{int getAmountPerTurn(const CvGameObject* object)const{++visits;return amount*object->factor;}};
struct CvPropertyManipulators{std::vector<CvPropertySource*> sources;const std::vector<CvPropertySource*>& getSources()const{return sources;}};
struct Info {CvPropertyManipulators sources;int line;const CvPropertyManipulators* getPropertyManipulators()const{return &sources;}int getPromotionLine()const{return line;}};
typedef Info CvPromotionInfo;
struct PromotionKeyedInfo{bool m_bHasPromotion;};
struct PropertyInfo{int weight;int getAIWeight()const{return weight;}};
struct LineInfo{bool buildup;bool isBuildUp()const{return buildup;}};
struct Globals{std::vector<PropertyInfo> properties;std::vector<Info> promotions;std::vector<LineInfo> lines;
 int getNumPropertyInfos()const{return properties.size();}const PropertyInfo& getPropertyInfo(int p)const{return properties[p];}
 const Info& getPromotionInfo(int p)const{return promotions[p];}const LineInfo& getPromotionLineInfo(int l)const{return lines[l];}}GC;
struct CvUnit{Info info;CvGameObject object;std::map<int,PromotionKeyedInfo> promotions;
 const Info& getUnitInfo()const{return info;}const CvGameObject* getGameObject()const{return &object;}
 const std::map<int,PromotionKeyedInfo>& getPromotionKeyedInfo()const{return promotions;}};
HELPERS
static unsigned seed=41;
int rnd(int n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
void reference(const CvUnit& unit,bool mobile,std::vector<int>& values){
 values.assign(GC.getNumPropertyInfos(),0);
 for(int p=0;p<GC.getNumPropertyInfos();++p){
  std::vector<const Info*> infos;infos.push_back(&unit.info);
  for(std::map<int,PromotionKeyedInfo>::const_iterator it=unit.promotions.begin();it!=unit.promotions.end();++it)
   if(it->second.m_bHasPromotion&&(!mobile||GC.promotions[it->first].line==-1||!GC.lines[GC.promotions[it->first].line].buildup))infos.push_back(&GC.promotions[it->first]);
  for(size_t i=0;i<infos.size();++i)for(size_t s=0;s<infos[i]->sources.sources.size();++s){const CvPropertySource* x=infos[i]->sources.sources[s];
   if(x->property==p&&x->type==1&&x->object==2)values[p]+=static_cast<const CvPropertySourceConstant*>(x)->getAmountPerTurn(&unit.object);}
  values[p]=std::max(0,std::min(1000000,values[p]*(GC.properties[p].weight/50)));
 }
}
int main(){
 GC.lines.resize(2);GC.lines[0].buildup=false;GC.lines[1].buildup=true;
 CvPropertySourceConstant sources[96];GC.promotions.resize(12);
 for(int trial=0;trial<12000;++trial){
  CvUnit unit;unit.object.factor=1+rnd(3);int count=1+rnd(96);GC.properties.resize(count);
  for(int p=0;p<count;++p)GC.properties[p].weight=(rnd(9)-4)*50;
  for(int b=0;b<12;++b){GC.promotions[b].sources.sources.clear();GC.promotions[b].line=(b%3)-1;unit.promotions[b].m_bHasPromotion=rnd(3)!=0;}
  for(int s=0;s<96;++s){sources[s].property=rnd(count+2)-1;sources[s].type=rnd(4)==0?0:1;sources[s].object=rnd(4)==0?0:2;sources[s].amount=rnd(41)-20;
   if(s<12)unit.info.sources.sources.push_back(&sources[s]);else GC.promotions[(s-12)%12].sources.sources.push_back(&sources[s]);}
  std::vector<int> current,mobile,wantCurrent,wantMobile;
  int best=propertyControlCapabilities(&unit,current,mobile);reference(unit,false,wantCurrent);reference(unit,true,wantMobile);
  assert(current==wantCurrent&&mobile==wantMobile);
  int expected=-1,score=0;for(int p=0;p<count;++p)if(wantCurrent[p]>score){score=wantCurrent[p];expected=p;}
  assert(best==expected);
  // No persistent capability cache: removal of a promotion/BuildUp is visible immediately.
  unit.promotions[2].m_bHasPromotion=false;unit.object.factor++;
  propertyControlCapabilities(&unit,current,mobile);reference(unit,false,wantCurrent);reference(unit,true,wantMobile);
  assert(current==wantCurrent&&mobile==wantMobile);
 }
 // New property index and a promotion-only source; BuildUp must not travel.
 {CvUnit unit;unit.object.factor=1;GC.properties.resize(97);for(int p=0;p<97;++p)GC.properties[p].weight=-100;
  sources[0].property=96;sources[0].type=1;sources[0].object=2;sources[0].amount=-12;
  GC.promotions[0].sources.sources.clear();GC.promotions[0].sources.sources.push_back(&sources[0]);GC.promotions[0].line=1;unit.promotions[0].m_bHasPromotion=true;
  std::vector<int> current,mobile;assert(propertyControlCapabilities(&unit,current,mobile)==96);assert(current[96]==24&&mobile[96]==0);
  unit.promotions[0].m_bHasPromotion=false;assert(propertyControlCapabilities(&unit,current,mobile)==-1);}
 printf("PASS step 1: 24000 capability comparisons, arbitrary property IDs, ordinary promotions, BuildUp removal, negative/positive effects and live expression changes\n");
 EXTRA_TESTS
 return 0;
}
'''
helpers=foreach(function(cpp,'void addPropertyControlSources(')+'\n'+function(cpp,'PropertyTypes propertyControlCapabilities('))
source=source.replace('HELPERS',helpers).replace('EXTRA_TESTS','')
compile_and_run(source,'property_control_optimization')

policy=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#define FAssert(x) assert(x)
#define nullptr NULL
typedef int PropertyTypes;enum{NO_PROPERTY=-1,MISSIONAI_PROPERTY_CONTROL_RESPONSE=1,MISSIONAI_PROPERTY_CONTROL_MAINTAIN=2};
struct CvPlot{int id,criminals;int getNumCriminals()const{return criminals;}};
struct CvCity{CvPlot tile;std::vector<int> needs;CvPlot* plot()const{return const_cast<CvPlot*>(&tile);}int getPropertyNeed(int p)const{return needs[p];}};
struct CvUnit{CvPlot* tile;int getOwner()const{return 0;}bool atPlot(const CvPlot* p)const{return tile==p;}CvPlot* plot()const{return tile;}};
static int scopeDepth=0;
struct PlotDangerCacheScope{PlotDangerCacheScope(int){++scopeDepth;}~PlotDangerCacheScope(){--scopeDepth;}};
struct CvUnitAI:CvUnit{mutable int calls,lastPath;std::vector<unsigned char> reachable;
 bool generateSafePathforVulnerable(const CvPlot* p)const{assert(scopeDepth==1);++calls;if(!reachable[p->id])return false;lastPath=p->id;return true;}};
struct CvPlayer{int responders[256],existing[256];int AI_plotTargetMissionAIs(const CvPlot* p,int mission,void*,int)const{return mission==1?responders[p->id]:existing[p->id];}}player;
#define GET_PLAYER(x) ::player
struct Globals{int minimum;int getC2C_MIN_PROP_CONTROL()const{return minimum;}}GC;
namespace scoring {int applyDistanceScoringFactor(int score,const CvPlot* from,const CvPlot* to,int){return from==to?score:score/(1+abs(from->id-to->id));}}
struct PropertyAmount{PropertyAmount(int prop,int score):prop(prop),score(score){}int prop,score;};
OLD_SCORE
NEW_SCORE
CANDIDATE
SELECTOR
static unsigned seed=147;
int rnd(int n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
int main(){
 CvCity cities[128];CvPlot origin;origin.id=150;origin.criminals=0;
 for(int i=0;i<128;++i){cities[i].tile.id=i;cities[i].tile.criminals=0;cities[i].needs.assign(97,0);}
 CvUnitAI unit;unit.tile=&origin;unit.reachable.assign(128,1);
 int savedZeroPaths=0,savedStayPaths=0;
 for(int trial=0;trial<12000;++trial){
  int property=rnd(97);GC.minimum=rnd(5);unit.tile=rnd(2)?&origin:&cities[rnd(128)].tile;
  std::vector<PropertyAmount> props;props.push_back(PropertyAmount(property,7));
  std::vector<PropertyControlCandidate> candidates;
  for(int i=0;i<128;++i){cities[i].tile.id=i;cities[i].tile.criminals=rnd(5);cities[i].needs.assign(97,0);cities[i].needs[property]=rnd(800)-400;
   player.responders[i]=rnd(4);player.existing[i]=rnd(4);unit.reachable[i]=rnd(3)!=0;
   assert(oldScore(props,&unit,&cities[i],property)==scorePropertyControlNeed(&unit,&cities[i],property,property,0));
   int score=scorePropertyControlNeed(&unit,&cities[i],property,property,0);
   candidates.push_back(PropertyControlCandidate(&cities[i],score,unit.atPlot(cities[i].plot())));
  }
  unit.calls=0;unit.lastPath=-1;int selected=selectPropertyControlCandidate(&unit,candidates);assert(scopeDepth==0);
  int expected=-1;
  for(int i=0;i<128;++i)if(candidates[i].score>0&&(candidates[i].current||unit.reachable[candidates[i].city->tile.id])){expected=i;break;}
  assert(selected==expected);
  if(selected>=0&&!candidates[selected].current)assert(unit.lastPath==candidates[selected].city->tile.id);
  if(selected>=0&&candidates[selected].current)++savedStayPaths;
 }
 // No demand -> no path calls, including when every city is unreachable.
 {std::vector<PropertyControlCandidate> candidates;for(int i=0;i<128;++i)candidates.push_back(PropertyControlCandidate(&cities[i],0,false));unit.calls=0;
  assert(selectPropertyControlCandidate(&unit,candidates)==-1&&unit.calls==0);savedZeroPaths=128;}
 // Equal need prefers the current city; a genuinely better city still wins.
 {unit.tile=&cities[1].tile;std::vector<PropertyControlCandidate> candidates;candidates.push_back(PropertyControlCandidate(&cities[0],100,false));candidates.push_back(PropertyControlCandidate(&cities[1],100,true));unit.calls=0;
  assert(selectPropertyControlCandidate(&unit,candidates)==0&&candidates[0].city==&cities[1]&&unit.calls==0);
  candidates.push_back(PropertyControlCandidate(&cities[2],200,false));unit.reachable[2]=1;
  assert(selectPropertyControlCandidate(&unit,candidates)==0&&candidates[0].city==&cities[2]&&unit.calls==1);}
 // A capability supplied only by BuildUp must not promise help in a remote city.
 unit.tile=&cities[0].tile;cities[0].needs.assign(97,50);cities[1].needs.assign(97,500);
 assert(scorePropertyControlNeed(&unit,&cities[0],96,NO_PROPERTY,0)>0);
 assert(scorePropertyControlNeed(&unit,&cities[1],96,NO_PROPERTY,0)==0);
 // BuildUp's extra effect is valuable in its current city and is not carried abroad.
 int ordinary=scorePropertyControlNeed(&unit,&cities[0],96,96,0);
 assert(scorePropertyControlNeed(&unit,&cities[0],96,96,0,24)>ordinary);
 assert(scorePropertyControlNeed(&unit,&cities[1],96,96,0,24)==scorePropertyControlNeed(&unit,&cities[1],96,96,0));
 // Crime's pre-existing extra staff rule follows its resolved XML ID.
 GC.minimum=0;player.existing[0]=1;player.responders[0]=0;cities[0].tile.criminals=2;cities[0].needs[96]=0;
 assert(scorePropertyControlNeed(&unit,&cities[0],96,96,96)>scorePropertyControlNeed(&unit,&cities[0],96,96,0));
 printf("PASS step 2: 1536000 unchanged scores without BuildUp loss; 12000 generic target selections; zero-demand paths avoided=%d; stay-path cases=%d; XML crime ID, local BuildUp retention and mobile filtering\n",savedZeroPaths,savedStayPaths);
}
'''
policy=policy.replace('OLD_SCORE',foreach(function(old,'int scorePropertyControlNeed(')).replace('scorePropertyControlNeed(','oldScore('))
policy=policy.replace('NEW_SCORE',function(cpp,'int scorePropertyControlNeed('))
policy=policy.replace('CANDIDATE',function(cpp,'struct PropertyControlCandidate')+';').replace('SELECTOR',function(cpp,'int selectPropertyControlCandidate('))
fulfill=function(cpp,'bool CvUnitAI::AI_fulfillPropertyControlNeed()')
assert 'generateSafePathforVulnerable(' not in fulfill
assert 'const CvPlot* endTurnPlot = selectedEndTurn;' in fulfill
assert 'Should Move for PropControl' in fulfill
# Stationed controllers may now elect to stay before pathfinding. The existing
# later lottery remains for other cases; the early roll is reused, not repeated.
assert 'stationedCity->getOwner() == getOwner() && propertyRelocationPreferred(candidates)' in fulfill
assert 'relocationRoll >= 0 ? relocationRoll :' in fulfill
assert fulfill.index('selectPropertyControlCandidate(')<fulfill.index('const int iValue = relocationRoll')
compile_and_run(policy,'property_control_targets')

construction=r'''
#include "ConstructionPathBound.h"
#include "SubduedAnimalPolicy.h"
#include <vector>
#include <map>
#include <hash_map>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define PROFILE(x)
#define nullptr NULL
typedef int BuildingTypes;typedef int DomainTypes;
enum{NO_BUILDING=-1,DOMAIN_SEA=1,MOVE_NO_ENEMY_TERRITORY=1,MOVE_OUR_TERRITORY=2,UNITAI_PROPERTY_CONTROL=8,UNITAI_PROPERTY_CONTROL_SEA=9,UNITAI_SUBDUED_ANIMAL=10};
struct CvUnitAI;
struct CvPlot{int id,owner;bool enemy;int getOwner()const{return owner;}bool isVisibleEnemyUnit(const CvUnitAI*)const{return enemy;}};
struct CvCity{CvPlot tile;int population;std::vector<int> value;std::vector<unsigned char> built;
 CvPlot* plot()const{return const_cast<CvPlot*>(&tile);}int getPopulation()const{return population;}int AI_buildingValue(int b)const{return value[b];}
 struct fn {struct predicate{int b;predicate(int b):b(b){}bool operator()(const CvCity* c)const{return c->built[b]!=0;}};static predicate hasBuilding(int b){return predicate(b);}};};
namespace algo{template<class T,class Pred>int count_if(const std::vector<T>& xs,Pred pred){return std::count_if(xs.begin(),xs.end(),pred);}}
struct Info{std::vector<int> buildings;int getNumBuildings()const{return buildings.size();}int getBuildings(int n)const{return buildings[n];}};
struct CvPlayerAI{std::vector<CvCity*> cities_;std::vector<int> count,needed;std::vector<unsigned char> globallyAllowed;
 const std::vector<CvCity*>& cities()const{return cities_;}bool canConstruct(int b,bool,bool,bool)const{return globallyAllowed[b]!=0;}
 int AI_getNumBuildingsNeeded(int b,bool)const{return needed[b];}int getBuildingCount(int b)const{return count[b];}}player;
#define GET_PLAYER(x) ::player
struct CityConstruct{const CvPlot* plot;int building;CityConstruct(const CvPlot* p,int b):plot(p),building(b){}bool operator<(const CityConstruct& x)const{return plot!=x.plot?plot<x.plot:building<x.building;}};
typedef std::map<CityConstruct,CvUnitAI*> CityConstructMap;
CityConstructMap assigned;
static int mapBuilds=0;
CityConstructMap getConstructBuildings(const CvPlayerAI&,const void*){++mapBuilds;return assigned;}
static unsigned randomSeed=14;
struct Globals{int getSorenRandNum(int n,const char*){randomSeed=randomSeed*1664525U+1013904223U;return (randomSeed>>8)%n;}}game;
struct GlobalWrapper{Globals& getGame(){return game;}}GC;
static int floods=0;
static unsigned floodWork=0;
struct CvReachablePlotSet{
 typedef int const_iterator;bool ready;
 CvReachablePlotSet(const void*,int,int range):ready(false){if(range!=-1)Populate(range);}
 void Populate(int){assert(!ready);ready=true;++floods;floodWork+=10000;}
 int find(const CvPlot* p)const;int end()const{return -1;}
};
struct CvUnitAI{
 Info info;Info* m_pUnitInfo;CvPlot tile;CvPlot* location;bool local;int role;mutable int path,constructChecks;std::vector<std::vector<unsigned char> > allowed;std::vector<unsigned char> reachable;
 CvUnitAI():m_pUnitInfo(&info),location(NULL),local(false),role(8),path(-1),constructChecks(0){tile.owner=0;tile.id=200;}
 int getOwner()const{return 0;}int getDomainType()const{return role==9?1:0;}int AI_getUnitAIType()const{return role;}void* getGroup()const{return NULL;}
 CvPlot* plot()const{return location?location:const_cast<CvPlot*>(&tile);}int getDecayedConstructProbability(int,int,int)const{return 100;}
 bool canConstruct(const CvPlot* p,int b)const{++constructChecks;return allowed[p->id][b]!=0;}
 bool generatePath(const CvPlot* p,int,bool,int* turns=NULL,int limit=MAX_INT)const{const int n=1+p->id%9;if(turns)*turns=n;if(!reachable[p->id]||n>limit)return false;path=p->id;return true;}
 CvPlot* getPathEndTurnPlot()const{return player.cities_[path]->plot();}
 int before(int,int,int,int,bool,CvPlot*&,CvPlot*&,CvUnitAI*&,int&);
 int after(int,int,int,int,bool,CvPlot*&,CvPlot*&,CvUnitAI*&,int&);
};
static CvUnitAI* active;
int CvReachablePlotSet::find(const CvPlot* p)const{assert(ready);return active->reachable[p->id]?p->id:-1;}
bool propertyControllerConstructsLocally(const CvUnitAI* unit){return unit->local;}
OLD_CONSTRUCT
NEW_CONSTRUCT
static unsigned seed=77;
int rnd(int n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
struct Result{int score,building,city,end;CvUnitAI* targeting;};
Result run(CvUnitAI& unit,bool after,int maxCount,int maxSingle,int decay,int threshold,bool same){
 CvPlot* end=NULL;CvPlot* city=NULL;CvUnitAI* targeting=NULL;int building=-1;unit.path=-1;randomSeed=14;
 int score=after?unit.after(maxCount,maxSingle,decay,threshold,same,city,end,targeting,building):unit.before(maxCount,maxSingle,decay,threshold,same,city,end,targeting,building);
 Result r={score,building,city?city->id:-1,end?end->id:-1,targeting};return r;
}
int main(){
 CvCity cities[48];CvUnitAI unit,other;active=&unit;
 for(int i=0;i<48;++i){cities[i].tile.id=i;cities[i].tile.owner=0;cities[i].value.assign(5,1);cities[i].built.assign(5,0);player.cities_.push_back(&cities[i]);}
 unit.info.buildings.push_back(0);unit.info.buildings.push_back(2);unit.info.buildings.push_back(4);
 unit.allowed.resize(48,std::vector<unsigned char>(5,0));unit.reachable.assign(48,1);
 player.count.assign(5,0);player.needed.assign(5,1);player.globallyAllowed.assign(5,1);
 for(int trial=0;trial<12000;++trial){
  unit.role=trial%3==0?3:trial%3==1?8:9;other.tile.owner=rnd(2);assigned.clear();
  for(int b=0;b<5;++b){player.count[b]=rnd(5);player.needed[b]=rnd(3);player.globallyAllowed[b]=rnd(5)!=0;}
  for(int i=0;i<48;++i){cities[i].population=1+rnd(50);cities[i].tile.enemy=rnd(9)==0;unit.reachable[i]=rnd(4)!=0;
   for(int b=0;b<5;++b){unit.allowed[i][b]=rnd(6)==0;cities[i].value[b]=rnd(100)-20;cities[i].built[b]=rnd(8)==0;
    if(rnd(13)==0)assigned.insert(std::make_pair(CityConstruct(cities[i].plot(),b),&other));}}
  int maxCount=1+rnd(50),maxSingle=rnd(6),decay=rnd(2)*50,threshold=rnd(30);bool same=rnd(2)!=0;
  Result before=run(unit,false,maxCount,maxSingle,decay,threshold,same),after=run(unit,true,maxCount,maxSingle,decay,threshold,same);
  assert(before.score==after.score&&before.building==after.building&&before.city==after.city&&before.end==after.end&&before.targeting==after.targeting);
 }
 // Model many property controllers with global availability but no legal city.
 player.count.assign(5,0);player.needed.assign(5,1);player.globallyAllowed.assign(5,1);assigned.clear();unit.role=8;
 for(int i=0;i<48;++i){cities[i].built.assign(5,0);unit.allowed[i].assign(5,0);unit.reachable[i]=1;}
 floods=0;mapBuilds=0;for(int i=0;i<1000;++i)run(unit,false,100,100,0,0,false);int oldFloods=floods,oldMaps=mapBuilds;
 floods=0;mapBuilds=0;for(int i=0;i<1000;++i)run(unit,true,100,100,0,0,false);assert(oldFloods==1000&&floods==0&&oldMaps==1000&&mapBuilds==0);
 printf("PASS step 3: 12000 exact construction decisions, all outputs, roles/limits/reservations/unreachable cities; no-legal-target flood/map calls for 1000 controllers: %d/%d -> %d/%d\n",oldFloods,oldMaps,floods,mapBuilds);
 long localCases=0;
 for(int trial=0;trial<6000;++trial){
  int here=rnd(48);unit.role=trial%2?8:9;unit.location=cities[here].plot();unit.local=true;
  assigned.clear();player.count.assign(5,0);player.needed.assign(5,1);player.globallyAllowed.assign(5,1);
  for(int i=0;i<48;++i){cities[i].population=1+rnd(50);cities[i].tile.enemy=rnd(7)==0;cities[i].built.assign(5,0);unit.reachable[i]=rnd(4)!=0;
   for(int b=0;b<5;++b){unit.allowed[i][b]=rnd(3)!=0;cities[i].value[b]=rnd(100)-15;}}
  unit.reachable[here]=1;
  std::vector<std::vector<unsigned char> > unmasked=unit.allowed;
  for(int i=0;i<48;++i)if(i!=here)unit.allowed[i].assign(5,0);
  Result a=run(unit,false,100,100,0,0,false);unit.allowed=unmasked;
  floods=0;Result b=run(unit,true,100,100,0,0,false);
  assert(a.score==b.score&&a.building==b.building&&a.city==b.city&&a.end==b.end&&a.targeting==b.targeting);
  assert(floods==0&&(b.city==-1||b.city==here));++localCases;
 }
 printf("PASS %ld on-site controller construction choices against original selector with remote targets masked; zero whole-map floods\n",localCases);

}
'''
construction=construction.replace('OLD_CONSTRUCT',foreach(function(old,'int CvUnitAI::getBestConstructValue(')).replace('CvUnitAI::getBestConstructValue(','CvUnitAI::before('))
construction=construction.replace('NEW_CONSTRUCT',foreach(function(cpp,'int CvUnitAI::getBestConstructValue(')).replace('CvUnitAI::getBestConstructValue(','CvUnitAI::after('))
compile_and_run(construction,'property_control_construction')
