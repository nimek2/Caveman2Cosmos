"""Extracted production selectors/blocks: pruning must preserve their results.

Synthetic restrictions and city reads deliberately exercise correctness only;
this fixture does not estimate game performance or reconstruct a save.
"""
from NativeRegression import ROOT, function, compile_and_run

player = (ROOT/'Sources/CvPlayer.cpp').read_text('latin1')
city = function((ROOT/'Sources/CvCityAI.cpp').read_text('latin1'), 'int CvCityAI::AI_specialistValue(')

def plain(name):
    return '\n'.join(line for line in (ROOT/'Sources'/name).read_text().splitlines()
                     if not line.startswith(('#include', '#pragma once')))

prefix = function(player, 'bool CvPlayer::canTrain(')
prefix = prefix[:prefix.index('\n\tif (kUnit.getStateReligion()')]+'\n return tail[eUnit];\n}\n'
source = r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#define NOMINMAX
#include <windows.h>
#define BOOST_155_USE_WINDOWS_H
#define BOOST_155_ALL_NO_LIB
#include <boost155/shared_ptr.hpp>
#define PROFILE_FUNC() ((void)0)
#define PROFILE_EXTRA_FUNC() ((void)0)
#define foreach_(decl,range) for(decl : range)
typedef int UnitTypes;typedef int UnitAITypes;typedef int TeamTypes;typedef int TechTypes;
enum{NO_UNIT=-1,NO_TEAM=-1,NO_TECH=-1,NO_ERA=-1,MAX_TEAMS=4};
struct CvUnitInfo {
 int tech=-1,obsolete=-1,cost=10,maxEra=-1,value=0;bool world=false,roles[2]={false,false};std::vector<int> extras;
 int getProductionCost()const{return cost;}int getPrereqAndTech()const{return tech;}int getObsoleteTech()const{return obsolete;}
 int getMaxStartEra()const{return maxEra;}const std::vector<int>& getPrereqAndTechs()const{return extras;}
 bool getUnitAIType(int r)const{return roles[r];}
};
struct CvTeam {std::vector<bool> tech;bool isHasTech(int t)const{return t<0||tech[t];}}teams[MAX_TEAMS];
struct Game {std::vector<bool> ever;int era=0;bool canEverTrain(int u)const{return ever[u];}int getStartEra()const{return era;}int AI_combatValue(int)const;};
struct Globals {std::vector<CvUnitInfo> units;Game game;int getNumUnitInfos()const{return int(units.size());}
 const CvUnitInfo& getUnitInfo(int u)const{return units[u];}const Game& getGame()const{return game;}}GC;
int Game::AI_combatValue(int u)const{return GC.units[u].value;}
#define GET_TEAM(t) teams[t]
static bool isWorldUnit(int u){return GC.units[u].world;}
@HEADER@
@IMPLEMENTATION@
struct CvPlayer {int team=0;bool npc=false;std::vector<bool> tail;
 int getTeam()const{return team;}bool isNPC()const{return npc;}
 bool canTrain(UnitTypes,bool=false,bool=false,bool=false,bool=false,UnitTypes=NO_UNIT)const;
 int getTypicalUnitValue(int)const;
};
@PREFIX@
@SELECTOR@
static unsigned seed=731;static unsigned rnd(){seed=seed*1664525u+1013904223u;return seed>>5;}
int main(){
 CvPlayer p;
 for(int n:{0,1,113,2074}){
  GC.units.assign(n,CvUnitInfo());GC.game.ever.assign(n,true);p.tail.assign(n,true);
  for(auto& t:teams)t.tech.assign(128,false);
  for(int u=0;u<n;++u){auto& x=GC.units[u];x.tech=int(rnd()%129)-1;x.obsolete=int(rnd()%129)-1;x.cost=rnd()%9==0?-1:10;
   x.world=rnd()%11==0;x.maxEra=rnd()%3==0?0:-1;if(rnd()%2)x.extras.push_back(rnd()%128);for(bool& r:x.roles)r=rnd()%2;}
  TrainableUnitIndex::reset();
  for(int trial=0;trial<200;++trial){
   p.team=trial%MAX_TEAMS;p.npc=trial%3==0;GC.game.era=trial%2;
   for(auto& t:teams)for(size_t i=0;i<t.tech.size();++i)t.tech[i]=rnd()%2;
   TrainableUnitIndex::invalidate(p.team);
   // Live availability and scores change independently of cached technology.
   for(int u=0;u<n;++u){GC.game.ever[u]=rnd()%5!=0;p.tail[u]=trial%7!=0&&rnd()%3!=0;
    GC.units[u].value=trial%5==0?0:trial%5==1?7:int(rnd()%31)-5;}
   for(int repeat=0;repeat<2;++repeat){
    for(int role=0;role<2;++role){int expected=0;
     for(int u=0;u<n;++u)if(GC.units[u].roles[role]&&p.canTrain(u))expected=std::max(expected,GC.game.AI_combatValue(u));
     assert(p.getTypicalUnitValue(role)==expected);}
    for(int u=0;u<n;++u)p.tail[u]=!p.tail[u];
   }
  }
 }
 puts("PASS 3200 selector cases: live restrictions, scores, zero/negative/tied maxima, empty catalog, team/technology invalidation");
}
'''
for key, value in dict(HEADER=plain('TrainableUnitIndex.h'), IMPLEMENTATION=plain('TrainableUnitIndex.inl'),
                       PREFIX=prefix, SELECTOR=function(player, 'int CvPlayer::getTypicalUnitValue(')).items():
    source = source.replace('@'+key+'@', value)
compile_and_run(source, 'TypicalUnitPruningRegression', architecture='x86')

# Compare extracted blocks with their pre-pruning arithmetic. The fixture's
# helpers record arguments: equal scores alone must not hide changed inputs.
health = city[city.index('\tconst int iSpecialistHealth ='):city.index('\n\t//\tKoshling - evaluate properties')]
crime = city[city.index('\tconst int iInvestigate ='):city.index('\n\treturn AI_isEmphasizeSpecialist')]
reference_health = r'''
 int h=GC.getSpecialistInfo(eSpecialist).getHealthPercent()/100;
 int a=GC.getSpecialistInfo(eSpecialist).getHappinessPercent()/100;
 int happy=happyLevel()-unhappyLevel(1)+getEspionageHappinessCounter();
 int healthy=goodHealth()-badHealth(false,std::max(0,(happy+1)/2))+getEspionageHealthCounter();
 int food=getYieldRate(YIELD_FOOD)-getFoodConsumedByPopulation()-std::max(0,-healthy);
 if(h)iValue+=healthValue(h,happy-getEspionageHappinessCounter()/2+std::max(0,a),healthy,food)*2;
 if(a)iValue+=happynessValue(a,happy,healthy)*2;
'''
reference_crime = r'''
 int n=plot()->getNumCriminals(),m=n*n;
 int investigate=GC.getSpecialistInfo(eSpecialist).getInvestigation();
 int insidious=GC.getSpecialistInfo(eSpecialist).getInsidiousness();
 iValue+=investigate+m*investigate;iValue-=insidious+m*insidious;
'''
functions = []
for name, body in [('healthBefore', reference_health), ('healthAfter', health),
                   ('crimeBefore', reference_crime), ('crimeAfter', crime)]:
    functions.append('int CvCityAI::%s(int eSpecialist,int iValue)const{\n%s\nreturn iValue;\n}' % (name, body))
source = (ROOT/'Test/SpecialistPruningFixture.cpp.in').read_text()
inputs = '''for(int h:{-199,-100,-99,-1,0,1,99,100,199})for(int a:{-100,-99,0,99,100})
 GC.specs.push_back(Spec{h,a,(h==100?5:0),(a==-100?-3:0)});
 std::vector<std::pair<int,int>> cities={{1,0},{5,17},{35,149}};'''
source = source.replace('@FUNCTIONS@', '\n'.join(functions)).replace('@INPUTS@', inputs)
compile_and_run(source, 'SpecialistPruningRegression', architecture='x86')
