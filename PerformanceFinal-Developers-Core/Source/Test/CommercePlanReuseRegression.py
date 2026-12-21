"""Execute the real review gate and verify the full planner stays unchanged."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvPlayerAI.cpp').read_text(encoding='latin1')
current=function(source,'void CvPlayerAI::AI_doCommerce(')
previous=function(subprocess.check_output(['git','show','98bf0a166:Sources/CvPlayerAI.cpp'],cwd=ROOT).decode('latin1'),'void CvPlayerAI::AI_doCommerce(')
tail='\tint64_t iGoldTarget = AI_goldTarget();'
assert current[current.index(tail):]==previous[previous.index(tail):].replace('\tconst TechTypes eCurrentResearch = getCurrentResearch();\n','')
gate=current[:current.index(tail)]+'\t++reviews;verifyGoldCommercePercent();\n}'
fixture=r'''
#include <cassert>
#include <cstdio>
#include <cstdint>
#include <climits>
#define PROFILE_FUNC()
#define FAssertMsg(condition,message) assert(condition)
typedef int TechTypes;
enum {NO_TECH=-1,AI_VICTORY_CULTURE2=2,AI_VICTORY_CULTURE3=4,AI_VICTORY_CULTURE4=8};
struct Game {int turn;int getGameTurn()const{return turn;}};
struct Globals {Game game;Game&getGame(){return game;}}GC;
struct CvTeamAI {bool war,plan;int progress;
 int getResearchProgress(int)const{return progress;}bool isAtWar()const{return war;}bool hasWarPlan(bool)const{return plan;}}team;
#define GET_TEAM(i) team
struct CvPlayerAI {
 bool npc,human,golden,trouble;int anarchy,tech,researchTurns,victory,id,rate,reviews,verifies;int64_t gold;
 bool isNPC()const{return npc;}bool isHumanPlayer()const{return human;}int getAnarchyTurns()const{return anarchy;}
 int getCurrentResearch()const{return tech;}int getTeam()const{return 0;}int getID()const{return id;}
 int getResearchTurnsLeft(int,bool)const{return researchTurns;}bool isGoldenAge()const{return golden;}
 bool AI_isDoVictoryStrategy(int flags)const{return(victory&flags)!=0;}bool AI_isFinancialTrouble()const{return trouble;}
 int64_t getGold()const{return gold;}int calculateGoldRate()const{return rate;}
 void verifyGoldCommercePercent(){++verifies;}void AI_doCommerce();
};
'''+gate+r'''
CvPlayerAI stable(){CvPlayerAI p={};p.tech=1;p.researchTurns=6;p.gold=300;p.rate=-20;team.war=team.plan=false;team.progress=30;return p;}
int main(){int checks=0;
 for(int war=0;war<2;++war)for(int plan=0;plan<2;++plan)for(int id=0;id<40;++id){CvPlayerAI p=stable();p.id=id;team.war=war;team.plan=plan;
  for(int turn=0;turn<90;++turn){GC.game.turn=turn;p.AI_doCommerce();}
  assert(p.reviews==30&&p.verifies==90);++checks;
 }
 for(int danger=0;danger<13;++danger)for(int id=0;id<40;++id)for(int turn=0;turn<9;++turn){
  CvPlayerAI p=stable();p.id=id;GC.game.turn=turn;
  switch(danger){case 0:p.tech=NO_TECH;break;case 1:team.progress=0;break;case 2:p.researchTurns=1;break;
   case 3:team.war=true;break;case 4:team.plan=true;break;case 5:p.golden=true;break;
   case 6:p.victory=2;break;case 7:p.victory=4;break;case 8:p.victory=8;break;
   case 9:p.trouble=true;break;case 10:p.gold=59;p.rate=-20;break;
   case 11:p.gold=0;p.rate=INT_MIN;break;case 12:p.researchTurns=0;break;}
  p.AI_doCommerce();assert(p.reviews==((danger==3||danger==4)?int((turn+id)%3==0):1)&&p.verifies==1);++checks;
 }
 for(int excluded=0;excluded<2;++excluded){CvPlayerAI p=stable();p.npc=excluded==0;p.anarchy=excluded==1;GC.game.turn=0;
  p.AI_doCommerce();assert(p.reviews==0&&p.verifies==0);++checks;
 }
 for(int large=0;large<2;++large){CvPlayerAI p=stable();p.gold=large?int64_t(INT_MAX)*4:60;GC.game.turn=1;
  p.AI_doCommerce();assert(p.reviews==0&&p.verifies==1);++checks;
 }
 printf("PASS %d actual commerce gate contracts: three-turn reviews in peace/war/planning, research/culture/golden-age/financial emergencies immediate, live gold verification, 64-bit forecast; full planner unchanged\n",checks);
}
'''
compile_and_run(fixture,'commerce_plan_reuse')
