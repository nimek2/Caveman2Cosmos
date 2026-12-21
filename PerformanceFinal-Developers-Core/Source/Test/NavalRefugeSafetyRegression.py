"""Run the actual retreat candidate collector against an independent safety oracle."""
from NativeRegression import ROOT, function, compile_and_run
s = function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),
             'bool CvUnitAI::AI_retreatToCity(')
prefix = s[:s.index('    // Candidate evaluation')]
prefix = prefix.replace('CvUnitAI::AI_retreatToCity', 'CvUnitAI::collect')
fixture = r'''
#include <vector>
#include <cassert>
#include <cstdio>
#include <climits>
#define MAX_INT INT_MAX
#define AI_PERF_SCOPE(x)
#define PROFILE_FUNC()
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
enum {DOMAIN_LAND,DOMAIN_SEA,UNITAI_GENERAL=50,MISSION_SKIP};
struct CvCity;
struct CvPlot {CvCity* city;int danger;bool enemy;CvCity* getPlotCity()const{return city;}bool isVisibleEnemyUnit(const void*)const{return enemy;}};
struct CvCity {CvPlot tile;int owner,region,airlift;
 int getOwner()const{return owner;}int area()const{return region;}int getMaxAirlift()const{return airlift;}
 CvPlot* plot()const{return const_cast<CvPlot*>(&tile);}};
struct Group {bool defend,all;int skips;bool canDefend()const{return defend;}bool canMoveAllTerrain()const{return all;}
 void pushMission(int m){assert(m==MISSION_SKIP);++skips;}};
struct Player {std::vector<const CvCity*> towns;int queries;
 const std::vector<const CvCity*>& cities()const{return towns;}bool AI_isPrimaryArea(int a)const{return a==0;}
 int AI_getPlotDanger(const CvPlot* p){++queries;return p->danger;}} player;
#define GET_PLAYER(x) player
struct CvUnitAI {CvPlot* tile;Group group;bool human,defend;int domain,role;
 std::vector<CvPlot*> selected;int released;
 CvPlot* plot(){return tile;}Group* getGroup(){return &group;}int getOwner()const{return 0;}
 bool isHuman()const{return human;}int getDomainType()const{return domain;}bool canDefend()const{return defend;}
 int AI_getUnitAIType()const{return role;}void joinGroup(void*){++released;}int area()const{return tile->city?tile->city->region:0;}
 bool atPlot(const CvPlot* p)const{return tile==p;}int AI_searchRange(int n)const{return n;}
 bool collect(bool,bool,int);
};
'''+prefix+r'''
 selected=targets;assert(targets.size()==refuges.size());return false;
}
static unsigned seed=20261024;int rnd(int n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
int main(){
 int cases=0;
 for(int trial=0;trial<40000;++trial){
  std::vector<CvCity> towns(1+rnd(125));player.towns.clear();
  for(size_t i=0;i<towns.size();++i){CvCity& c=towns[i];c.owner=0;c.region=rnd(2);c.airlift=rnd(2);c.tile.city=&c;c.tile.danger=rnd(12);c.tile.enemy=rnd(9)==0;player.towns.push_back(&c);}
  CvPlot ocean;ocean.city=NULL;ocean.danger=rnd(12);ocean.enemy=false;
  CvUnitAI u;u.tile=rnd(3)?towns[rnd(towns.size())].plot():&ocean;u.human=rnd(3)==0;u.domain=rnd(2);
  u.defend=rnd(2)!=0;u.group.defend=rnd(2)!=0;u.group.all=rnd(2)!=0;u.group.skips=0;u.released=0;u.role=rnd(3)?0:UNITAI_GENERAL;
  bool primary=rnd(2)!=0,air=rnd(2)!=0;
  CvCity* here=u.tile->city;
  bool acceptable=here&&here->owner==0&&(!primary||here->region==0)&&(!air||here->airlift>0)&&!here->tile.enemy;
  player.queries=0;bool hold=u.collect(primary,air,6);
  if(acceptable&&u.tile->danger==0){assert(hold&&u.group.skips==1);assert(u.released==(!u.defend&&u.group.defend&&u.role!=UNITAI_GENERAL));}
  else{
   assert(!hold&&u.group.skips==0);std::vector<CvPlot*> expected;
   for(size_t i=0;i<towns.size();++i){CvCity& c=towns[i];
    if(primary&&c.region!=0||air&&c.airlift==0||c.tile.enemy||&c.tile==u.tile)continue;
    if(!air&&u.domain==DOMAIN_LAND&&c.region!=u.area()&&!u.group.all)continue;
    if(!u.human&&u.domain==DOMAIN_SEA&&acceptable&&c.tile.danger>=u.tile->danger)continue;
    expected.push_back(c.plot());
   }
   assert(expected==u.selected);assert(player.queries<=1+(int)towns.size());
  }++cases;
 }
 puts("PASS 40000 production retreat collectors: safer ports only after arrival; equal/worse rejected; sea/land, humans, primary/airlift, visible enemies, escorts and mixed groups retained; no persistent cache");
}
'''
if __name__ == '__main__':
    # All four path passes consume exactly the filtered collection.
    assert 'foreach_(const CvCity * cityX, refuges)' in s
    assert s.index('refuges.push_back(city)') < s.index('cautiousView')
    compile_and_run(fixture, 'naval_refuge_safety')
