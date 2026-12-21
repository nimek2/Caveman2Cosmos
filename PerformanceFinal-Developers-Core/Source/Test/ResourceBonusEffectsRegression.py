"""Compare actual city bonus-processing methods against the pre-filter commit."""
from pathlib import Path
import os, subprocess
root=Path(__file__).resolve().parents[1]
sdk=Path('C:/civ4-dev/Caveman2Cosmos/Build/deps')
out=root/'Build/ResourceBonusEffectsTests'
out.mkdir(exist_ok=True)
old=subprocess.check_output(['git','show','b7fb1fac09af8bb2abc8f828d573595404dee3ae:Sources/CvCity.cpp'],cwd=root).decode('latin1')
new=(root/'Sources/CvCity.cpp').read_text(encoding='latin1')
def function(s,sig):
 a=s.index(sig);b=s.index('{',a);depth=1;e=b+1
 while depth:
  depth+=(s[e]=='{')-(s[e]=='}');e+=1
 return s[a:e].replace('CvCity::','City::')
signatures=['int CvCity::getBonusPower(', 'int CvCity::getBonusYieldRateModifier(YieldTypes eIndex, BonusTypes eBonus)',
 'int CvCity::getBonusCommerceRateModifier(CommerceTypes eIndex, BonusTypes eBonus)',
 'int CvCity::getBonusCommercePercentChanges(CommerceTypes eIndex, BonusTypes eBonus)', 'void CvCity::processBonus(']
body=r'''
#include <algorithm>
#include <vector>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <boost155/foreach.hpp>
#define foreach_(x,y) BOOST_155_FOREACH(x,y)
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define CHECK(x) if(!(x)){printf("FAIL line %d\n",__LINE__);return 1;}
typedef int BonusTypes;typedef int BuildingTypes;typedef int YieldTypes;typedef int CommerceTypes;typedef int TraitTypes;
typedef std::pair<int,int> BonusModifier;
const int NO_BONUS=-1,NO_YIELD=-1,NUM_YIELD_TYPES=3,NUM_COMMERCE_TYPES=4,RQ_YIELD_CHANGE=1,B=40,R=8;
namespace ResourcePerfComparison {enum Scope{BONUS_EFFECTS};struct Timer{Timer(Scope){}};}
namespace EconomyPhasePerf {enum Scope{BONUS_HEALTH,BONUS_HAPPINESS,BONUS_POWER,BONUS_YIELD,BONUS_COMMERCE,BONUS_VICINITY};struct Timer{Timer(Scope){}};}
struct Values {int v[R];Values(){std::memset(v,0,sizeof(v));}int getValue(int r)const{return v[r];}};
struct Info {
 Values health,happy;int power;int yield[R][3],commerce[R][4],percent[R][4],changes[R][3];bool quantity[R][3],vicinity;
 Info():power(-1),vicinity(false){std::memset(yield,0,sizeof(yield));std::memset(commerce,0,sizeof(commerce));std::memset(percent,0,sizeof(percent));std::memset(changes,0,sizeof(changes));std::memset(quantity,0,sizeof(quantity));}
 const Values& getBonusHealthChanges()const{return health;}
 const Values& getBonusHappinessChanges()const{return happy;}
 int getPowerBonus()const{return power;}
 int getBonusYieldModifier(int r,int y)const{return yield[r][y];}
 int getBonusCommerceModifier(int r,int c)const{return commerce[r][c];}
 int getBonusCommercePercentChanges(int r,int c)const{return percent[r][c];}
 int getBonusYieldChanges(int r,int y)const{return changes[r][y];}
 int getVicinityBonusYieldChanges(int,int)const{return vicinity;}
 bool hasResourceQuantityEffect(int,int r,int y)const{return quantity[r][y];}
};
struct Bonus {int health,happy;int getHealth()const{return health;}int getHappiness()const{return happy;}};
struct Trait {std::vector<BonusModifier> happiness;const std::vector<BonusModifier>& getBonusHappinessChanges()const{return happiness;}};
struct Globals {Info buildings[B];Bonus resources[R];Trait traits[2];const Info& getBuildingInfo(int b)const{return buildings[b];}const Bonus& getBonusInfo(int r)const{return resources[r];}int getNumTraitInfos()const{return 2;}const Trait& getTraitInfo(int t)const{return traits[t];}} GC;
struct Player {bool traits[2];bool hasTrait(int t)const{return traits[t];}} player;
#define GET_PLAYER(id) player
struct Result {int goodHealth,badHealth,goodHappy,badHappy,power,yield[3],commerce[4],percent[4],buildingYield[B][3],updates;Result(){std::memset(this,0,sizeof(*this));}};
struct CityBase {
 std::vector<BuildingTypes> m_hasBuildings;bool disabled[B],religious[B];mutable unsigned long probes;Result result;
 CityBase():probes(0){std::memset(disabled,0,sizeof(disabled));std::memset(religious,0,sizeof(religious));}
 std::vector<BuildingTypes> getHasBuildings()const{return m_hasBuildings;}
 bool isDisabledBuilding(int b)const{++probes;return disabled[b];}
 bool isReligiouslyLimitedBuilding(int b)const{return religious[b];}
 int getOwner()const{return 0;}
 void changeBonusGoodHealth(int v){result.goodHealth+=v;}void changeBonusBadHealth(int v){result.badHealth+=v;}
 void changeBonusGoodHappiness(int v){result.goodHappy+=v;}void changeBonusBadHappiness(int v){result.badHappy+=v;}
 void changePowerCount(int v){result.power+=v;}
 void changeBonusYieldRateModifier(int y,int v){result.yield[y]+=v;}
 void changeBonusCommerceRateModifier(int c,int v){result.commerce[c]+=v;}
 void changeBonusCommercePercentChanges(int c,int v){result.percent[c]+=v;}
 int getBuildingYieldChange(int b,int y)const{return result.buildingYield[b][y];}
 void updateYieldRate(int b,int y,int v){result.buildingYield[b][y]=v;++result.updates;}
};
CITY_METHODS
unsigned int seed=19;
int random(int n){seed=1664525U*seed+1013904223U;return (seed>>8)%n;}
int sparse(){return random(10) ? 0 : random(41)-20;}
int main(){unsigned long before=0,after=0;
 for(int test=0;test<4000;++test){
  legacy::City a;optimized::City b;
  for(int r=0;r<R;++r){GC.resources[r].health=random(9)-4;GC.resources[r].happy=random(9)-4;}
  for(int t=0;t<2;++t){player.traits[t]=random(2)!=0;GC.traits[t].happiness.clear();for(int r=0;r<R;++r)GC.traits[t].happiness.push_back(BonusModifier(r,random(7)-3));}
  for(int k=0;k<B;++k){
   if(random(4)){a.m_hasBuildings.push_back(k);b.m_hasBuildings.push_back(k);}
   a.disabled[k]=b.disabled[k]=random(4)==0;a.religious[k]=b.religious[k]=random(7)==0;
   Info& info=GC.buildings[k];info.power=random(R+3)-3;info.vicinity=random(8)==0;
   for(int r=0;r<R;++r){info.health.v[r]=sparse();info.happy.v[r]=sparse();
    for(int y=0;y<3;++y){info.yield[r][y]=sparse();info.changes[r][y]=sparse();info.quantity[r][y]=random(3)==0;}
    for(int c=0;c<4;++c){info.commerce[r][c]=sparse();info.percent[r][c]=sparse();}
   }
  }
  // Exercise losses/gains, all signed effects, disabled/religious buildings,
  // traits, native vicinity callbacks and quantity-effect exclusions.
  for(int r=0;r<R;++r){
   CHECK(a.getBonusPower(r)==b.getBonusPower(r));
   for(int y=0;y<3;++y)CHECK(a.getBonusYieldRateModifier(y,r)==b.getBonusYieldRateModifier(y,r));
   for(int c=0;c<4;++c){CHECK(a.getBonusCommerceRateModifier(c,r)==b.getBonusCommerceRateModifier(c,r));CHECK(a.getBonusCommercePercentChanges(c,r)==b.getBonusCommercePercentChanges(c,r));}
   int sign=random(2) ? 1 : -1;a.processBonus(r,sign);b.processBonus(r,sign);
   CHECK(std::memcmp(&a.result,&b.result,sizeof(Result))==0);
  }
  before+=a.probes;after+=b.probes;
 }
 CHECK(after<=before);
 printf("PASS: 32000 actual resource transitions; signed/trait/religious/disabled/quantity/vicinity effects unchanged; disabled probes %lu -> %lu\n",before,after);
 return 0;
}
'''
declarations='class City:public CityBase {public:int getBonusPower(BonusTypes)const;int getBonusYieldRateModifier(YieldTypes,BonusTypes)const;int getBonusCommerceRateModifier(CommerceTypes,BonusTypes)const;int getBonusCommercePercentChanges(CommerceTypes,BonusTypes)const;void processBonus(BonusTypes,int);};\n'
methods=''
for name,s in [('legacy',old),('optimized',new)]:
 methods+='namespace '+name+' {\n'+declarations+'\n'.join(function(s,sig) for sig in signatures)+'\n}\n'
body=body.replace('CITY_METHODS',methods)
(out/'regression.cpp').write_text(body)
toolkit=sdk/'Microsoft Visual C++ Toolkit 2003'
env=dict(os.environ);env['PATH']=str(toolkit/'bin')+os.pathsep+env['PATH']
subprocess.run([str(toolkit/'bin/cl.exe'),'/nologo','/O2','/MD','/EHsc','/I'+str(toolkit/'include'),'/I'+str(sdk/'Boost-1.55.0/include'),'/Fe'+str(out/'regression.exe'),'/Fo'+str(out/'regression.obj'),str(out/'regression.cpp'),'/link','/LIBPATH:'+str(toolkit/'lib')],cwd=out,env=env,check=True)
subprocess.run([str(out/'regression.exe')],cwd=out,env=env,check=True)
