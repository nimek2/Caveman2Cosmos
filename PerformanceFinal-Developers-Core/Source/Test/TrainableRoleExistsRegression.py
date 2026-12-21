"""Actual existence helper vs the old best-unit existence query, no turn cache."""
from NativeRegression import ROOT,function,compile_and_run
text=(ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1')
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include "TargetDecisionDiagnostics.h"
#define PROFILE_EXTRA_FUNC()
typedef int UnitTypes;typedef int UnitAITypes;enum{NO_UNIT=-1};
int calls=0,values=0,infos=0;
struct CvCity {std::vector<bool> train;bool canTrain(int u)const{++calls;return train[u];}
 struct fn{struct Train{int u;Train(int x):u(x){}bool operator()(const CvCity* c)const{return c->canTrain(u);}};static Train canTrain(int u){return Train(u);}};};
namespace algo {template<class T,class P>bool none_of(const T& v,P p){for(size_t i=0;i<v.size();++i)if(p(v[i]))return false;return true;}}
struct Globals{int getNumUnitInfos(){return infos;}}GC;
struct CvPlayer{
 std::vector<CvCity*> list;std::vector<int> value;
 const std::vector<CvCity*>& cities()const{return list;}
 int AI_unitValue(int u,int,const void*)const{++values;return value[u];}
 int getBestUnitType(int)const;bool hasTrainableUnitForAI(int)const;
};
'''+function(text,'UnitTypes CvPlayer::getBestUnitType(')+'\n'+function(text,'bool CvPlayer::hasTrainableUnitForAI(')+r'''
unsigned seed=827;int rnd(int n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
int main(){long oldCalls=0,newCalls=0;CvPlayer p;
 for(int trial=0;trial<20000;++trial){infos=rnd(300);std::vector<CvCity> c(rnd(15));p.list.clear();p.value.assign(infos,0);
  for(size_t i=0;i<c.size();++i){c[i].train.assign(infos,false);for(int u=0;u<infos;++u)c[i].train[u]=rnd(15)==0;p.list.push_back(&c[i]);}
  for(int u=0;u<infos;++u)p.value[u]=rnd(12)==0?rnd(201)-100:0;
  calls=values=0;bool old=p.getBestUnitType(0)!=NO_UNIT;oldCalls+=calls;int beforeValues=values,beforeCalls=calls;
  calls=values=0;bool now=p.hasTrainableUnitForAI(0);newCalls+=calls;
  assert(old==now&&calls<=beforeCalls&&values<=beforeValues);
  // Changes are immediately visible: no stale per-turn availability answer.
  if(infos){p.value[0]=1;if(!c.empty()){c[0].train[0]=true;assert(p.hasTrainableUnitForAI(0));}}
 }
 assert(newCalls<oldCalls);printf("PASS 20000 actual best/existence queries: positive/zero/negative values, cities, availability changes; canTrain %ld -> %ld\n",oldCalls,newCalls);
}
'''
compile_and_run(fixture,'trainable_role_exists')
