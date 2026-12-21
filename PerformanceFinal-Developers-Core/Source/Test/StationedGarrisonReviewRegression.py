"""Exercise the real retained-order gate, including garrison reaffirmation."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
text=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
body=function(text,'void CvUnitAI::AI_cityDefenseMove(')
old=function(subprocess.check_output(['git','show','98bf0a166:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1'),'void CvUnitAI::AI_cityDefenseMove(')
start=body.index('\tbool bDanger =')
end=body.index('\tif (MISSIONAI_REGROUP ==')
assert body[:start]==old[:old.index('\tbool bDanger =')]
assert body[end:]==old[old.index('\tif (MISSIONAI_REGROUP =='):]
block=body[start:end]
fixture=r'''
#include <cassert>
#include <cstdio>
#include <cstddef>
enum {DOMAIN_LAND=0,MISSION_SKIP=1,MISSIONAI_GUARD_CITY=2};
struct Game {int turn;int getGameTurn()const{return turn;}};
struct Globals {Game game;Game&getGame(){return game;}}GC;
struct CvCity {int owner;bool danger;int getOwner()const{return owner;}bool AI_isDanger()const{return danger;}};
struct Group {int size,mission,affirmations,orders;
 int getNumUnits()const{return size;}int AI_getMissionAIType()const{return mission;}
 void AI_setAsGarrison(CvCity*){++affirmations;}
 void pushMission(int type,int,int,int,bool,bool,int ai,void*){assert(type==MISSION_SKIP&&ai==MISSIONAI_GUARD_CITY);++orders;}
};
struct Plot {CvCity*city;int enemies,damage,feature;
 CvCity*getPlotCity()const{return city;}int getNumVisibleEnemyUnits(int)const{return enemies;}
 int getTotalTurnDamage(Group*)const{return damage;}int getFeatureTurnDamage()const{return feature;}};
struct Player {bool danger;bool AI_getAnyPlotDanger(Plot*,int range){assert(range==3);return danger;}}player;
#define GET_PLAYER(id) player
struct CvUnitAI {
 bool human,cargo,assigned;int domain,damage,id,reviews;Group group;Plot tile;
 Plot*plot(){return &tile;}Group*getGroup(){return &group;}int getOwner()const{return 0;}
 bool isHuman()const{return human;}bool isCargo()const{return cargo;}int getDomainType()const{return domain;}
 bool AI_isCityGarrison(CvCity*)const{return assigned;}int getDamage()const{return damage;}int getID()const{return id;}
 void review(){
'''+block+r'''
  ++reviews;
 }
};
CvUnitAI stable(CvCity&city){CvUnitAI u={};u.assigned=true;u.group.size=1;u.group.mission=MISSIONAI_GUARD_CITY;u.tile.city=&city;city.owner=0;city.danger=false;player.danger=false;return u;}
int main(){int checks=0;
 for(int id=0;id<200;++id){CvCity city;CvUnitAI u=stable(city);u.id=id;
  for(int turn=0;turn<90;++turn){GC.game.turn=turn;u.review();}
  assert(u.reviews==30&&u.group.orders==60&&u.group.affirmations==60);++checks;
 }
 for(int safety=0;safety<13;++safety)for(int turn=0;turn<9;++turn){CvCity city;CvUnitAI u=stable(city);GC.game.turn=turn;
  switch(safety){case 0:player.danger=true;break;case 1:u.tile.city=NULL;break;case 2:city.owner=1;break;
   case 3:u.human=true;break;case 4:u.cargo=true;break;case 5:u.domain=1;break;case 6:u.group.size=2;break;
   case 7:u.group.mission=3;break;case 8:u.assigned=false;break;case 9:u.damage=1;break;
   case 10:city.danger=true;break;case 11:u.tile.enemies=1;break;case 12:u.tile.damage=1;break;}
  u.review();assert(u.reviews==1&&u.group.orders==0&&u.group.affirmations==0);++checks;
 }
 {CvCity city;CvUnitAI u=stable(city);GC.game.turn=1;u.tile.feature=1;u.review();assert(u.reviews==1&&u.group.orders==0);++checks;}
 printf("PASS %d actual garrison gate contracts: accepted singleton order only, three-turn review, all danger/damage/mission/ownership gates immediate, reaffirm before skip; prior urgent prefix and full planner unchanged\n",checks);
}
'''
compile_and_run(fixture,'stationed_garrison_review')
