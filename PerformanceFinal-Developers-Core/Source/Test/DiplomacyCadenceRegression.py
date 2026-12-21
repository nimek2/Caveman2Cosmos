"""Check production contact cadence and keep existing-deal review outside it."""
from NativeRegression import ROOT, function, compile_and_run

text=(ROOT/'Sources/CvPlayerAI.cpp').read_text('latin1')
body=function(text,'void CvPlayerAI::AI_doDiplo(')
start=body.index('const int diplomacyReviewInterval =')
end=body.index('const bool mapReview =',start)
condition=body[start:body.index(';',end)+1]
assert body.count('if (routineDiplomacy)')==0
assert body.count('if (routineDiplomacy && canContact(')==1
assert body.index('const auto ensureReceivableTechs') < body.index('AI_doDiplo.preCalcTechSources')
assert body.count('ensureReceivableTechs();')==1
assert body.index('AI Diplo Trade Tech') < body.index('ensureReceivableTechs();') < body.index('receivableTechs.find(eCandidateTech)')
assert body.index('AI_doDiplo.Existing') < body.index('if (routineDiplomacy && canContact(')
assert 'if (routineDiplomacy)' not in body[body.index('for (int iPass'):body.index('AI_doDiplo.Existing')]
# Peace is evaluated independently by team AI; it is not under the new gate.
team=(ROOT/'Sources/CvTeamAI.cpp').read_text('latin1')
assert 'AI_doPeace();' in team

source=r'''
#include <cassert>
#include <cstdio>
struct Game{int turn;int getGameTurn()const{return turn;}}game;
struct Globals{Game&getGame(){return game;}}GC;
struct Team{bool war;int getAtWarCount(bool)const{return war?1:0;}}team;
#define GET_TEAM(x) team
struct Player{int id;int getTeam()const{return id;}int getID()const{return id;}bool due()const;};
bool Player::due()const{
'''+condition+r'''
 return routineDiplomacy;
}
int main(){int checks=0;
 for(int first=0;first<300;first+=3){int scheduled[3]={0,0,0};
  for(int id=0;id<36;++id){Player p={id};int contacts=0;
   for(int t=first;t<first+3;++t){game.turn=t;team.war=false;if(p.due()){++contacts;++scheduled[t-first];}
    team.war=true;assert(p.due()==((t+id)%3==0));++checks;}
   assert(contacts==1);
  }
  assert(scheduled[0]==12&&scheduled[1]==12&&scheduled[2]==12);
 }
 printf("PASS diplomacy cadence: %d peace/war phase checks; one proactive round per three turns, balanced player phases; existing-deal and independent peace code audited\n",checks);
}
'''
if __name__=='__main__':compile_and_run(source,'diplomacy_cadence')
