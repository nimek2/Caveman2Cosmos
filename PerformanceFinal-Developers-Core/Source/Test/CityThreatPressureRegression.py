"""Run the complete real AI_cityThreat against signed danger and caching cases."""
from NativeRegression import ROOT, function, compile_and_run

body = function((ROOT/'Sources/CvCityAI.cpp').read_text(encoding='latin1'),
                'int CvCityAI::AI_cityThreat(')
new = '2 * std::max(0, GET_PLAYER(getOwner()).AI_getPlotDanger(plot(), 3, false))'
old = '2 * GET_PLAYER(getOwner()).AI_getPlotDanger(plot(), 3, false)'
assert body.count(new) == 1
reference = body.replace(new, old).replace('CvCityAI::AI_cityThreat(', 'CvCityAI::reference(')
fixture = r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstddef>
#define PROFILE_FUNC()
typedef int TeamTypes;typedef int PlayerTypes;
enum{NO_TEAM=-1,MAX_PLAYERS=2,DEFAULT_PLAYER_CLOSENESS=10,AI_VICTORY_CULTURE3=3,COMMERCE_CULTURE=2};
int danger=0,queries=0,flags=0;
struct Plot {};
struct World {int getOceanMinAreaSize()const{return 1;}};
struct Map {int getWorldSize()const{return 0;}};
struct Game {bool culturalVictoryValid()const{return false;}};
struct Globals {World getWorldInfo(int)const{return World();}Map getMap()const{return Map();}
 Game getGame()const{return Game();}int getNumCultureLevelInfos()const{return 5;}} GC;
struct Player {bool isAliveAndTeam(int team)const{return (flags&32)&&(team==NO_TEAM||team==99);}
 int getCurrentEra()const{return 6;}bool AI_isDoVictoryStrategy(int)const{return (flags&2)!=0;}
 int AI_getPlotDanger(const Plot*,int,bool)const{++queries;return danger;}} player;
#define GET_PLAYER(x) player
struct CvCityAI {int m_iCityThreat,m_iCityThreatModifier;
 CvCityAI():m_iCityThreat(-1),m_iCityThreatModifier(0){}
 int getOwner()const{return 0;}int evaluateDanger()const{return 100;}
 int AI_playerCloseness(int,int)const{return 10;}
 int getPlayerDangerPercentage(int,int& m)const{m=(flags&32)?7:0;return 100;}
 bool isCoastal(int)const{return (flags&1)!=0;}
 int getNumActiveWorldWonders()const{return (flags&4)?2:0;}
 int getTotalCommerceRateModifier(int)const{return 40;}
 int getCultureLevel()const{return (flags&8)?4:1;}
 int getRevolutionIndex()const{return (flags&16)?800:100;}
 const Plot* plot()const{static Plot p;return &p;}
 int AI_cityThreat(TeamTypes,int* =NULL);int reference(TeamTypes,int* =NULL);
};
''' + body + chr(10) + reference + r'''
int main(){int cases=0;
 for(flags=0;flags<32;++flags)for(danger=-500;danger<=100;++danger){
  CvCityAI now,old;int modifier=-999,oldModifier=-998;
  int v=now.AI_cityThreat(NO_TEAM,&modifier),prior=old.reference(NO_TEAM,&oldModifier);
  assert(modifier==oldModifier);
  assert(v==prior+2*(std::max(0,danger)-danger));
  assert(v>=100);
  if(danger>=0)assert(v==prior);
  int calls=queries;assert(now.AI_cityThreat(NO_TEAM)==v);assert(queries==calls);
  ++cases;
 }
 // Same two cities, same strategic geography, only this army's location changes.
 // The old signed term makes the current gathering place unattractive each turn.
 flags=0;danger=-221;CvCityAI occupied,oldOccupied;
 int occupiedValue=occupied.AI_cityThreat(NO_TEAM),oldOccupiedValue=oldOccupied.reference(NO_TEAM);
 danger=0;CvCityAI empty,oldEmpty;
 int emptyValue=empty.AI_cityThreat(NO_TEAM),oldEmptyValue=oldEmpty.reference(NO_TEAM);
 assert(oldOccupiedValue<0&&oldEmptyValue>oldOccupiedValue);
 assert(occupiedValue==emptyValue);
 assert(occupiedValue/5>emptyValue/7);
 danger=30;CvCityAI pressured;assert(pressured.AI_cityThreat(NO_TEAM)>emptyValue);
 printf("PASS %d complete AI_cityThreat executions: signed defensive balance, positive pressure unchanged, all existing city bonuses and cached result retained; 221-unit self-repulsion reproduced\n",cases);
}
'''
if __name__ == '__main__':
    compile_and_run(fixture, 'city_threat_pressure')
