"""Compare production espionage guards/cost reuse with the pre-change validator.

The reference is pinned to performanceFinal e80e25f2b. Compile extracted C++
with the native VC7.1 toolchain; do not launch the game. Valuation after the
legality check must remain byte-for-byte identical, including its RNG calls.
"""
import subprocess
from NativeRegression import ROOT, compile_and_run, function

BASE = 'e80e25f2b9709831a30bd99143b849b9ec7b15fc'


def previous(name):
    return subprocess.check_output(
        ['git', 'show', BASE + ':Sources/' + name], cwd=ROOT).decode('utf-8-sig')


player = (ROOT/'Sources/CvPlayer.cpp').read_text(encoding='utf-8-sig')
ai = (ROOT/'Sources/CvPlayerAI.cpp').read_text(encoding='utf-8-sig')
signature = 'bool CvPlayer::canDoEspionageMission('
legacy = function(previous('CvPlayer.cpp'), signature).replace(
    'CvPlayer::canDoEspionageMission(', 'CvPlayer::legacyCanDo(')
current = function(player, signature)
helper = function(player, 'bool CvPlayer::canDoEspionageMissionAndGetCost(')
ai_signature = 'int CvPlayerAI::AI_espionageVal('
legacy_ai = function(previous('CvPlayerAI.cpp'), ai_signature)
current_ai = function(ai, ai_signature)
tail = '\tconst bool bMalicious ='
assert legacy_ai[legacy_ai.index(tail):] == current_ai[current_ai.index(tail):]

# Exercise the actual AI entry guards and cost handoff with a deterministic
# scoring stand-in. The production scoring/RNG tail is checked unchanged above.
def ai_entry(body, name, old=False):
    prefix = body[:body.index(tail)]
    prefix = prefix.replace('CvPlayerAI::AI_espionageVal(', 'CvPlayer::'+name+'(')
    if old:
        prefix = prefix.replace('!canDoEspionageMission(', '!legacyCanDo(')
    return prefix + '''
    ++valuationCalls;
    rngState = rngState * 1664525u + 1013904223u;
    observedCost = iCost;
    return 1 + int((rngState >> 16) % 997) + iCost % 100;
}
'''


fixture = r'''
#include <cassert>
#include <cstdio>
#include <climits>
typedef int EspionageMissionTypes;
typedef int PlayerTypes;
typedef int TeamTypes;
typedef int GameOptionTypes;
const int NO_PLAYER=-1, NO_TECH=-1, NO_GAMEOPTION=-1;
const int GAMEOPTION_UNSUPPORTED_REVOLUTION=1;
#define PROFILE_FUNC()
#define FAssertMsg(a,b) assert(a)
namespace TradeNetworkViews { struct EconomicReadScope {}; }
struct CvUnit { int discount; };
struct CvCity { bool power; bool isPower()const{return power;} };
struct CvPlot { CvCity* city; CvCity* getPlotCity()const{return city;} };
struct CvEspionageMissionInfo {
 int tech,option; bool buy,destroy,nuke,revolt,disablePower,warWeariness;
 int getTechPrereq()const{return tech;}
 int getPrereqGameOption()const{return option;}
 int getBuyUnitCostFactor()const{return buy?1:0;}
 int getDestroyUnitCostFactor()const{return destroy?1:0;}
 bool isNuke()const{return nuke;} bool isRevolt()const{return revolt;}
 bool isDisablePower()const{return disablePower;}
 int getWarWearinessCounter()const{return warWeariness?1:0;}
};
struct Game { bool options[2];bool isOption(int i)const{return options[i];} };
struct Globals {
 CvEspionageMissionInfo mission;Game game;bool bribe,assassinate;
 const CvEspionageMissionInfo& getEspionageMissionInfo(int)const{return mission;}
 bool isSS_BRIBE()const{return bribe;}bool isSS_ASSASSINATE()const{return assassinate;}
 const Game& getGame()const{return game;}
} GC;
struct Team {
 bool met,tech,war;int points;
 bool isHasMet(int)const{return met;}bool isHasTech(int)const{return tech;}
 bool isAtWar()const{return war;}int getEspionagePointsAgainstTeam(int)const{return points;}
} teams[2];
int costCalls=0,baseCost=0,valuationCalls=0,observedCost=-1;
unsigned rngState=0;
const CvPlot* lastPlot=0;const CvUnit* lastUnit=0;int lastData=0,lastTarget=0;
struct CvPlayer {
 bool alive,nukes;int id;
 int getID()const{return id;}int getTeam()const{return id;}
 bool isAlive()const{return alive;}bool isNukesValid()const{return nukes;}
 int getEspionageMissionCost(int,int target,const CvPlot* plot,int data,const CvUnit* unit=0)const {
  ++costCalls;lastTarget=target;lastPlot=plot;lastData=data;lastUnit=unit;
  return baseCost < 0 ? baseCost : (unit && baseCost>=unit->discount?baseCost-unit->discount:baseCost);
 }
 bool legacyCanDo(int,int,const CvPlot*,int,const CvUnit*)const;
 bool canDoEspionageMission(int,int,const CvPlot*,int,const CvUnit*)const;
 bool canDoEspionageMissionAndGetCost(int,int,const CvPlot*,int,const CvUnit*,int&)const;
 int legacyValue(int,int,const CvPlot*,int)const;
 int currentValue(int,int,const CvPlot*,int)const;
} players[2];
#define GET_PLAYER(i) players[i]
#define GET_TEAM(i) teams[i]
'''+legacy+'\n'+current+'\n'+helper+'\n'+ai_entry(legacy_ai, 'legacyValue', True)+ai_entry(current_ai, 'currentValue')+r'''
unsigned randomState=94271;
unsigned nextRandom(){randomState=randomState*1664525u+1013904223u;return randomState;}
int cases=0,legalCases=0,cheapRejected=0;
void compare(PlayerTypes target,const CvPlot* plot,const CvUnit* unit){
 int cost=-99;
 costCalls=0;
 bool expected=players[0].legacyCanDo(0,target,plot,37,unit);
 int oldCalls=costCalls;
 costCalls=0;
 bool actual=players[0].canDoEspionageMissionAndGetCost(0,target,plot,37,unit,cost);
 assert(actual==expected && costCalls<=1 && costCalls<=oldCalls);
 if(!costCalls){assert(!actual && cost==-1);++cheapRejected;}
 if(actual){
  ++legalCases;
  assert(costCalls==1 && lastPlot==plot && lastUnit==unit && lastData==37 && lastTarget==target);
  int expectedCost=baseCost<0?baseCost:(unit&&baseCost>=unit->discount?baseCost-unit->discount:baseCost);
  assert(cost==expectedCost);
 }
 costCalls=0;
 assert(players[0].canDoEspionageMission(0,target,plot,37,unit)==expected && costCalls<=1);
 if(plot){
  costCalls=valuationCalls=0;rngState=12983;observedCost=-1;
  int oldValue=players[0].legacyValue(target,0,plot,37);
  int oldValCalls=valuationCalls,oldCostCalls=costCalls,oldObserved=observedCost;
  unsigned oldRng=rngState;
  costCalls=valuationCalls=0;rngState=12983;observedCost=-1;
  assert(players[0].currentValue(target,0,plot,37)==oldValue);
  assert(rngState==oldRng && valuationCalls==oldValCalls && observedCost==oldObserved);
  assert(costCalls<=1 && costCalls<=oldCostCalls);
  if(oldValCalls)assert(oldCostCalls==2 && costCalls==1);
 }
 ++cases;
}
void setup(unsigned mask,CvCity& city,CvPlot& plot){
 players[0].id=0;players[1].id=1;players[0].alive=true;
 players[1].alive=(mask&1)==0;teams[0].met=(mask&2)==0;
 teams[0].tech=(mask&4)==0;GC.bribe=(mask&8)==0;
 GC.assassinate=(mask&16)==0;GC.game.options[0]=(mask&32)==0;
 players[0].nukes=(mask&64)==0;GC.game.options[1]=(mask&128)==0;
 plot.city=(mask&512)?0:&city;city.power=(mask&1024)==0;
 teams[1].war=(mask&2048)==0;
 GC.mission.tech=0;GC.mission.option=0;
 GC.mission.buy=GC.mission.destroy=GC.mission.nuke=GC.mission.revolt=true;
 GC.mission.disablePower=GC.mission.warWeariness=true;
}
int main(){
 CvCity city;CvPlot plot;CvUnit spy;spy.discount=2;
 const int costs[]={-1,0,1,23,INT_MAX};
 const int points[]={-1,0,1,22,23,INT_MAX};
 for(unsigned mask=0;mask<4096;++mask){
  setup(mask,city,plot);
  for(int c=0;c<5;++c)for(int p=0;p<6;++p){
   baseCost=costs[c];teams[0].points=points[p];
   compare(1,(mask&256)?0:&plot,(c&1)?&spy:0);
   if(mask || points[p]<=0)assert(costCalls==0);
  }
 }
 for(int i=0;i<100000;++i){
  unsigned bits=nextRandom()>>8;setup(bits&4095,city,plot);
  GC.mission.tech=(bits&4096)?NO_TECH:0;
  GC.mission.option=(bits&8192)?NO_GAMEOPTION:0;
  GC.mission.buy=(bits&16384)!=0;GC.mission.destroy=(bits&32768)!=0;
  GC.mission.nuke=(bits&65536)!=0;GC.mission.revolt=(bits&131072)!=0;
  GC.mission.disablePower=(bits&262144)!=0;GC.mission.warWeariness=(bits&524288)!=0;
  baseCost=costs[(nextRandom()>>16)%5];teams[0].points=points[(nextRandom()>>16)%6];
  int target=int((nextRandom()>>16)%3)-1;
  compare(target,(bits&256)?0:&plot,(bits&1048576)?&spy:0);
 }
 // Ordered candidates, including invalid/expensive missions and tied values:
 // preserve each score, best choice, and the RNG across the entire decision.
 int values[64],oldBest=-1,oldBestValue=0;
 rngState=739174;valuationCalls=costCalls=0;
 for(int j=0;j<64;++j){
  setup(j%7==0?32:0,city,plot);teams[0].points=23;
  baseCost=costs[j%5];
  values[j]=players[0].legacyValue(1,0,&plot,37);
  if(values[j]>oldBestValue){oldBestValue=values[j];oldBest=j;}
 }
 unsigned decisionRng=rngState;int decisionCalls=valuationCalls;
 rngState=739174;valuationCalls=costCalls=0;
 int best=-1,bestValue=0;
 for(int k=0;k<64;++k){
  setup(k%7==0?32:0,city,plot);teams[0].points=23;
  baseCost=costs[k%5];
  int value=players[0].currentValue(1,0,&plot,37);
  assert(value==values[k]);
  if(value>bestValue){bestValue=value;best=k;}
 }
 assert(best==oldBest && bestValue==oldBestValue && rngState==decisionRng && valuationCalls==decisionCalls);
 setup(0,city,plot);teams[0].points=INT_MAX;baseCost=23;
 for(int i=0;i<100;++i)compare(1,&plot,&spy);
 assert(legalCases>100 && cheapRejected>100000);
 printf("PASS %d legality/cost/valuation comparisons; %d legal, %d cheap rejects; one cost at most, unchanged scoring tail and RNG entry.\n",cases,legalCases,cheapRejected);
}
'''

if __name__ == '__main__':
    compile_and_run(fixture, 'EspionageMissionCostRegression')
