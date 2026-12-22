"""Actual full city-route selectors; same choices with fewer network searches."""
from pathlib import Path
import sys,subprocess
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Test'))
from NativeRegression import function,compile_and_run
baseline='2f9241f57'if '--nearest-first'in sys.argv else 'e6834762e'
old=subprocess.check_output(['git','show',baseline+':Sources/CvCityAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvCityAI.cpp').read_text(encoding='latin1')
code=r'''
#define _SILENCE_STDEXT_HASH_DEPRECATION_WARNINGS
#include <hash_map>
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
unsigned long GetCurrentThreadId(){return 1;}
#include "WorkerRouteQueryMemo.h"
namespace RoadConnectivity {bool connected(int,const void*,const void*){return false;}}
#define PROFILE_FUNC()
typedef int PlayerTypes;const int NO_PLAYER=-1,MAX_PLAYERS=4,MAX_INT=INT_MAX;
struct IDInfo{int owner,id;IDInfo():owner(-1),id(-1){}void reset(){owner=id=-1;}bool operator==(const IDInfo& x)const{return owner==x.owner&&id==x.id;}};
struct CvArea{int id;int getID()const{return id;}};
struct CvCity{int owner,id,x,y;CvArea* a;int getOwner()const{return owner;}int getTeam()const;int getX()const{return x;}int getY()const{return y;}CvArea* area()const{return a;}const CvCity*plot()const{return this;}IDInfo getIDInfo()const{IDInfo r;r.owner=owner;r.id=id;return r;}};
struct CvCityAI:CvCity{mutable IDInfo m_routeToCity;void AI_updateRouteToCity()const;};
struct Before:CvCity{mutable IDInfo m_routeToCity;void AI_updateRouteToCity()const;};
struct Player{int team;std::vector<CvCity*> ownCities;int getTeam()const{return team;}const std::vector<CvCity*>&cities()const{return ownCities;}}players[MAX_PLAYERS];
#define GET_PLAYER(p) players[p]
int CvCity::getTeam()const{return players[owner].team;}
int distances[200],connected[200];unsigned long searches=0,work=0;
int plotDistance(int,int,int x,int){return distances[x];}
struct Face{void ForceReset(int*){}bool GeneratePath(int*,int,int,int x,int,bool,int,bool){++searches;work+=1+distances[x]*distances[x];return connected[x]!=0;}};
struct DLL{Face f;Face*getFAStarIFace(){return &f;}}dll,*gDLL=&dll;
struct Map{int getType()const{return 0;}int numPlots()const{return 200;}};struct Globals{int f;Map map;Map&getMap(){return map;}int&getRouteFinder(){return f;}}GC;
namespace SmartPath {
 enum {Routes};
 struct Finder {
  Finder(int,const CvCity*,int){}
  bool reaches(const CvCity& city)const{++searches;const int x=city.getX();work+=1+distances[x]*distances[x];return connected[x]!=0;}
 };
}
'''
for text,name in ((old,'Before'),(new,'CvCityAI')):
 body=function(text,'void CvCityAI::AI_updateRouteToCity() const').replace('CvCityAI::',name+'::')
 body=body.replace('foreach_(CvCity * pLoopCity, GET_PLAYER((PlayerTypes)iI).cities())','for(size_t c=0;c<players[iI].ownCities.size();++c) if(CvCity* pLoopCity=players[iI].ownCities[c])')
 code+=body+'\n'
code+=r'''
unsigned rng=71217;unsigned next(){rng=rng*1664525u+1013904223u;return rng>>8;}
int main(){unsigned checks=0;unsigned long oldPaths=0,newPaths=0,oldWork=0,newWork=0;
 CvArea areas[2];areas[0].id=0;areas[1].id=1;
 for(int trial=0;trial<30000;++trial){
  Before old;CvCityAI fixed;CvCity cities[120];int owner=trial%2;
  old.owner=fixed.owner=owner;old.id=fixed.id=0;old.x=fixed.x=0;old.y=fixed.y=0;old.a=fixed.a=&areas[0];
  for(int p=0;p<MAX_PLAYERS;++p){players[p].ownCities.clear();players[p].team=next()%2;}
  players[owner].ownCities.push_back(&old);
  int n=2+next()%118;
  for(int i=1;i<n;++i){CvCity& c=cities[i];c.owner=next()%MAX_PLAYERS;c.id=i;c.x=i;c.y=0;c.a=&areas[next()%2];players[c.owner].ownCities.push_back(&c);distances[i]=next()%40;connected[i]=(next()%4)==0;}
  for(int repeat=0;repeat<2;++repeat){
   searches=work=0;players[owner].ownCities[0]=&old;old.AI_updateRouteToCity();unsigned long before=searches;oldPaths+=before;oldWork+=work;
   searches=work=0;players[owner].ownCities[0]=&fixed;fixed.AI_updateRouteToCity();newPaths+=searches;newWork+=work;
   assert(old.m_routeToCity==fixed.m_routeToCity);assert(searches<=before);++checks;
   // Match the existing area's positive/negative cache behavior, including
   // an unchanged owner and a changed answer from the controlled path service.
   for(int i=1;i<n;++i)connected[i]=next()%2;
  }
 }
 // Equal distances retain the first unconnected city, even across allies.
 // Every connected city must still be tested when no incumbent exists.
 assert(oldPaths>10000 && newPaths>1000 && newPaths<oldPaths);
 printf("PASS %u full selector contracts; paths %lu -> %lu; controlled path-work proxy %lu -> %lu (not A-star seconds). Owner/team/area, ties, disconnected and all-connected cache outcomes preserved.\n",checks,oldPaths,newPaths,oldWork,newWork);
}
'''
print('Actual full selector baseline:',baseline,flush=True)
compile_and_run(code,'route_city_bound')
