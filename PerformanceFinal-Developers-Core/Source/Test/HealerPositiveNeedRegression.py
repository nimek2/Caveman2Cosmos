"""Actual generic selector and healer caller; zero need cannot request travel."""
from NativeRegression import ROOT,function,compile_and_run
from pathlib import Path
import os,subprocess
old=subprocess.check_output(['git','show','e153d25b3:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
src=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
sig='ScoreResult<ItemTy_> findBestScore('
before=function(old,sig).replace(' findBestScore(',' before(')
after=function(src,sig).replace(' findBestScore(',' after(')
fixture=r'''
#include <vector>
#include <algorithm>
#include <functional>
#include <cassert>
#include <cstdio>
#include <boost155/function.hpp>
#include <boost155/bind.hpp>
namespace bst=boost155;using namespace boost155;
namespace algo {template<class T,class F>void sort(T& t,F f){std::sort(t.begin(),t.end(),f);}}
struct CvPlot{int id;bool unsafe;int getX()const{return id;}int getY()const{return 0;}};
struct CvCity{int id,score;bool safe;CvPlot tile;CvPlot* plot()const{return const_cast<CvPlot*>(&tile);}int getX()const{return id;}int getY()const{return 0;}};
namespace scoring {
template<class T>struct ItemScore{T* item;int score;ItemScore(T* t=0,int s=0):item(t),score(s){}bool operator<(const ItemScore& b)const{return score<b.score;}bool operator>(const ItemScore& b)const{return score>b.score;}};
struct GreatestScore{};struct LeastScore{};
namespace detail{
 template<class T>bool validationFnUnwrap(bst::function<bool(const T*)> fn,const ItemScore<T>& s){return fn(s.item);}
 template<class T,class C>struct ScoringTraits{};
 template<class T>struct ScoringTraits<T,GreatestScore>{typedef std::greater<T> compare;};
 template<class T>struct ScoringTraits<T,LeastScore>{typedef std::less<T> compare;};
}
template<class T>struct ScoreResult{bool found;ItemScore<T> result;ScoreResult(bool b,const ItemScore<T>& r):found(b),result(r){}};
template<class ItemTy_,class Compare_,class Itr_>
BEFORE
template<class ItemTy_,class Compare_,class Itr_>
AFTER
}
int validations=0;int score(const CvCity* c){return c->score;}bool validate(const CvCity* c){++validations;return c->safe;}
struct Player{std::vector<CvCity*> list;std::vector<CvCity*>::iterator beginCities()const{return const_cast<Player*>(this)->list.begin();}std::vector<CvCity*>::iterator endCities()const{return const_cast<Player*>(this)->list.end();}}player;
typedef Player CvPlayer;
inline Player& getFakePlayer(){return player;}
#define GET_PLAYER(x) getFakePlayer()
typedef int UnitCombatTypes;typedef int DomainTypes;
enum{NO_UNITCOMBAT=-1,MISSION_SKIP,MISSION_MOVE_TO,MOVE_WITH_CAUTION,MISSIONAI_HEAL_SUPPORT,MISSIONAI_WAIT_FOR_ESCORT};
struct Group{int selected;bool wait;Group():selected(-1),wait(false){}bool pushMissionInternal(int,int x,int,int,bool,bool,int,const CvPlot*){selected=x;return true;}void pushMission(int,int,int,int,bool,bool,int){wait=true;}};
struct CvUnitAI{CvPlot* here;mutable const CvPlot* end;Group group;mutable int paths;
 CvUnitAI():here(0),end(0),paths(0){}int getBestHealingType()const{return 0;}int getDomainType()const{return 0;}int getOwner()const{return 0;}
 bool exposedToDanger(const CvPlot* p,int odds)const{assert(odds==80);return p->unsafe;}
 bool atPlot(const CvPlot* p)const{return p==here;}int scoreCityHealerNeed(int,int,const CvCity* c)const{return c->score;}
 bool generateSafePathforVulnerable(const CvPlot* p)const{++paths;end=p;for(size_t i=0;i<player.list.size();++i)if(player.list[i]->plot()==p)return player.list[i]->safe;return false;}
 Group* getGroup(){return &group;}const CvPlot* getPathEndTurnPlot()const{return end;}
 bool AI_fulfillCityHealerNeed(const CvPlot*);bool originalCityNeed(const CvPlot*);
};
bool canSafePathToCity(const CvUnitAI* u,const CvCity* c){return const_cast<CvUnitAI*>(u)->generateSafePathforVulnerable(c->plot());}
SAFETY_HELPERS
CALLER
CALLER_OLD
unsigned seed=981;int rnd(int n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
int main(){int cases=0;long oldPaths=0,newPaths=0;
 for(int sample=0;sample<12000;++sample){CvCity cities[32];player.list.clear();int best=0;
  for(int i=0;i<32;++i){cities[i].id=cities[i].tile.id=i;cities[i].score=sample%2?0:rnd(15)-4;cities[i].safe=rnd(5)!=0;cities[i].tile.unsafe=rnd(3)==0;player.list.push_back(&cities[i]);if(cities[i].safe&&!cities[i].tile.unsafe)best=std::max(best,cities[i].score);}
  // Default generic behavior, including least-score consumers, remains exact.
  for(int mode=0;mode<2;++mode){using namespace scoring;validations=0;ScoreResult<CvCity> a=mode?before<CvCity,GreatestScore>(player.beginCities(),player.endCities(),score,validate):before<CvCity,LeastScore>(player.beginCities(),player.endCities(),score,validate);int calls=validations;validations=0;ScoreResult<CvCity> b=mode?after<CvCity,GreatestScore>(player.beginCities(),player.endCities(),score,validate):after<CvCity,LeastScore>(player.beginCities(),player.endCities(),score,validate);assert(a.found==b.found&&a.result.item==b.result.item&&calls==validations);++cases;}
  CvUnitAI previous;previous.originalCityNeed(0);oldPaths+=previous.paths;
  CvUnitAI u;bool got=u.AI_fulfillCityHealerNeed(0);newPaths+=u.paths;assert(got==(best>0));
  if(best<=0)assert(u.paths==0&&u.group.selected==-1&&!u.group.wait);
  else{assert(u.group.selected>=0&&cities[u.group.selected].score==best&&cities[u.group.selected].safe);}
 }
 printf("PASS 12000 real healer callers, %d unchanged generic greatest/least-score cases; empty demand -> no paths or mission, positive reachable safe needs retained; validation+dispatch paths %ld -> %ld\n",cases,oldPaths,newPaths);
}
'''.replace('BEFORE',before).replace('AFTER',after).replace('SAFETY_HELPERS','namespace scoring {\n'+function(src,'bool healerTargetSafe(')+'\n'+function(src,'bool canHealerPathToCity(')+'\n}\n').replace('CALLER_OLD',function(old,'bool CvUnitAI::AI_fulfillCityHealerNeed(').replace('::AI_fulfillCityHealerNeed(','::originalCityNeed(').replace('findBestScore<','before<')).replace('CALLER',function(src,'bool CvUnitAI::AI_fulfillCityHealerNeed(').replace('findBestScore<','after<'))
common=Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=ROOT,text=True).strip())
if not common.is_absolute():common=ROOT/common
os.environ['INCLUDE']=str(common.resolve().parent/'Build/deps/Boost-1.55.0/include')+os.pathsep+os.environ.get('INCLUDE','')
compile_and_run(fixture,'HealerPositiveNeedRegression')
