"""Actual permanent-guard departure count and actual city happiness predicate."""
from NativeRegression import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvCityAI.cpp').read_text(encoding='latin1')
header=(ROOT/'Sources/CityGuardHappinessDeparture.h').read_text()
fixture=r'''
#include <vector>
#define PROFILE_FUNC()
#include <algorithm>
#include <cassert>
#include <cstdio>
#define foreach_(decl,seq) for(size_t ix=0;ix<(seq).size();++ix) for(bool once=true;once;once=false) for(decl=(seq)[ix];once;once=false)
struct CvPlot;
struct CvUnit {int owner;bool dead,military,city;CvPlot*tile;
 bool isDead()const{return dead;}bool atPlot(const CvPlot*p)const{return tile==p;}int getOwner()const{return owner;}};
struct CvPlot {std::vector<const CvUnit*> roster;const std::vector<const CvUnit*>&units()const{return roster;}};
struct CvSelectionGroup {std::vector<const CvUnit*> roster;const std::vector<const CvUnit*>&units()const{return roster;}};
bool PUF_isMilitaryHappiness(const CvUnit*u,int,int,void*){return u->military;}
bool PUF_isCityAIType(const CvUnit*u,int,int,void*){return u->city;}
struct Player {int per;int getHappyPerMilitaryUnit()const{return per;}}player;
#define GET_PLAYER(x) ::player
struct CvCityAI {int need;CvPlot tile;int getOwner()const{return 0;}const CvPlot*plot()const{return &tile;}
 int happyLevel()const{int n=0;for(const CvUnit*u:tile.roster)if(!u->dead&&u->owner==0&&u->military)++n;return n*player.per-need;}int unhappyLevel(int)const{return 0;}
 bool AI_isAdequateHappinessMilitary(int iExtra=0)const;};
HEADER
PREDICATE
int main(){
 player.per=1;CvCityAI city;city.need=3;CvPlot outside;CvSelectionGroup army;
 CvUnit guards[3];for(int i=0;i<3;++i){guards[i]={0,false,true,true,&city.tile};city.tile.roster.push_back(&guards[i]);}
 CvUnit soldiers[7];for(int i=0;i<7;++i){soldiers[i]={0,false,true,false,&city.tile};city.tile.roster.push_back(&soldiers[i]);army.roster.push_back(&soldiers[i]);}
 assert(!city.AI_isAdequateHappinessMilitary(-7)); // Old call steals a soldier despite adequate permanent guards.
 assert(cityGuardHappinessDeparture(&army,&city.tile)==0);
 assert(city.AI_isAdequateHappinessMilitary(-cityGuardHappinessDeparture(&army,&city.tile)));
 army.roster.push_back(&guards[0]);assert(cityGuardHappinessDeparture(&army,&city.tile)==1);
 assert(!city.AI_isAdequateHappinessMilitary(-cityGuardHappinessDeparture(&army,&city.tile))); // A real required guard still cannot leave.
 city.need=2;assert(city.AI_isAdequateHappinessMilitary(-cityGuardHappinessDeparture(&army,&city.tile)));
 city.need=4;assert(!city.AI_isAdequateHappinessMilitary(0)); // Existing true deficit may recall field troops.
 int cases=0;
 for(int bits=0;bits<16;++bits){CvUnit u={0,(bits&1)!=0,(bits&2)!=0,(bits&4)!=0,(bits&8)?&outside:&city.tile};
  CvSelectionGroup g;g.roster.push_back(&u);
  assert(cityGuardHappinessDeparture(&g,&city.tile)==(bits==6?1:0));++cases;}
 army.roster.clear();assert(cityGuardHappinessDeparture(&army,&city.tile)==0);
 printf("PASS real assault-stack double subtraction reproduced and corrected; permanent-guard departures, mixed groups, genuine shortages, dead/non-happiness/off-city members (%d eligibility cases)\n",cases);
}
'''
fixture=fixture.replace('HEADER',header).replace('PREDICATE',function(source,'bool CvCityAI::AI_isAdequateHappinessMilitary('))
compile_and_run(fixture,'GuardHappinessDeparture')
unit=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
guard=function(unit,'bool CvUnitAI::AI_guardCity(')
assert 'const int happinessDeparture = cityGuardHappinessDeparture(getGroup(), pPlot);' in guard
assert 'pCity->AI_isAdequateHappinessMilitary(-happinessDeparture)' in guard
assert 'pCity->AI_isAdequateHappinessMilitary(-std::min(1, happinessDeparture))' in guard
assert 'AI_isAdequateHappinessMilitary(-getGroup()->getNumUnits())' not in guard
print('PASS actual local guard uses permanent departures; strength and emergency guards retained')
