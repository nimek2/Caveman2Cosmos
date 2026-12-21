"""Run the actual religion turn and conversion legality across review boundaries."""
import re
from NativeRegression import ROOT, function, compile_and_run

ai = (ROOT/'Sources/CvPlayerAI.cpp').read_text('latin1')
player = (ROOT/'Sources/CvPlayer.cpp').read_text('latin1')
interval = re.search(r'^#define CIVIC_CHANGE_DELAY\s+\((\d+)\)', ai, re.M).group(1)
source = r'''
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define FAssertMsg(condition,message) assert(condition)
typedef int ReligionTypes;
enum {NO_RELIGION=-1};
struct Globals {int getNumReligionInfos()const{return 5;}} GC;
struct CvPlayer {
 bool npc,anarchy,state;int conversion,last,available;
 bool isNPC()const{return npc;}bool isAnarchy()const{return anarchy;}
 int getConversionTimer()const{return conversion;}bool isStateReligion()const{return state;}
 int getLastStateReligion()const{return last;}bool canDoReligion(int r)const{return available&(1<<r);}
 bool canChangeReligion()const;bool canConvert(ReligionTypes)const;
};
struct CvPlayerAI:CvPlayer {
 int timer,best,reviews,evaluations,conversions;
 bool isHumanPlayer()const{return false;}
 int AI_getReligionTimer()const{return timer;}void AI_changeReligionTimer(int n){timer+=n;}
 void AI_setReligionTimer(int n){timer=n;}
 bool canChangeReligion(){++reviews;return CvPlayer::canChangeReligion();}
 int AI_bestReligion(){++evaluations;return best;}
 int getStateReligion()const{return last;}
 void convert(int religion){assert(canConvert(religion));last=religion;++conversions;}
 void AI_doReligion();
};
'''+function(player, 'bool CvPlayer::canChangeReligion() const')+'\n'+function(player, 'bool CvPlayer::canConvert(ReligionTypes eReligion) const')+'\n#define CIVIC_CHANGE_DELAY '+interval+'\n'+function(ai, 'void CvPlayerAI::AI_doReligion()')+r'''
int main(){assert(CIVIC_CHANGE_DELAY==10);int checks=0;
 const int timers[]={0,1,2,9,10,15};
 for(int initial:timers)for(int flags=0;flags<32;++flags){
  CvPlayerAI p={};p.npc=flags&1;p.anarchy=flags&2;p.state=!(flags&4);
  p.conversion=(flags&8)?4:0;p.available=(flags&16)?0:31;
  p.last=0;p.best=0;p.timer=initial;
  const int first=initial>0?initial-1:0;
  for(int turn=0;turn<51;++turn){int previous=p.reviews;
   p.AI_doReligion();
   bool due=!p.npc&&turn>=first&&(turn-first)%10==0;
   assert(p.reviews-previous==int(due));assert(p.conversions==0);
   if(p.npc)assert(p.timer==initial);
   else assert(p.timer>=0&&p.timer<=((initial>10)?initial:10));
   assert(p.evaluations==((!p.npc&&!p.anarchy&&p.state&&!p.conversion&&p.available)?p.reviews:0));
   ++checks;
  }
 }
 // A new preferred faith waits for review, then uses the native conversion gate.
 for(int preferred=-1;preferred<5;++preferred){
  CvPlayerAI p={};p.state=true;p.available=31;p.last=0;p.best=0;
  p.AI_doReligion();assert(p.timer==10&&p.evaluations==1);
  p.best=preferred;
  for(int turn=1;turn<10;++turn){p.AI_doReligion();assert(p.evaluations==1&&p.last==0);++checks;}
  p.AI_doReligion();assert(p.evaluations==2&&p.timer==10);
  assert(p.last==((preferred==NO_RELIGION)?0:preferred));
  assert(p.conversions==int(preferred>0));
  for(int turn=1;turn<10;++turn){p.AI_doReligion();assert(p.evaluations==2);++checks;}
  p.AI_doReligion();assert(p.evaluations==3&&p.timer==10);++checks;
 }
 printf("PASS %d religion cadence boundaries: ten-turn reviews including unchanged/blocked decisions, legacy timers, NPCs and actual conversion legality; no game launched\n",checks);
}
'''

if __name__ == '__main__':
    compile_and_run(source, 'religion_review_cadence')
