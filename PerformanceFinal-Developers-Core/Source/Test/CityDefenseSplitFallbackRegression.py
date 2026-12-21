"""Actual city-defense tail and real Size Matters eligibility: action or normal wait."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
current=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
# Compare the actual performance parent, preserving its own existing priorities.
previous=subprocess.check_output(['git','show','3412ff2c1:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
old=function(previous,'void CvUnitAI::AI_cityDefenseMove(');new=function(current,'void CvUnitAI::AI_cityDefenseMove(')
start='\n\tif (getGroup()->getNumUnits() > 20)'
assert old.split(start)[0]==new.split(start)[0], 'Every higher-priority defense/attack/load/contract action must remain unchanged'
unit=(ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
cpp=r'''
#include <cassert>
#include <cstdio>
#define LOG_UNIT_BLOCK(level,body)
const int MISSION_SKIP=1,GAMEOPTION_COMBAT_SIZE_MATTERS=0;
struct Game{bool sm;bool isOption(int)const{return sm;}};
struct Globals{Game game;const Game&getGame()const{return game;}} GC;
struct CvSelectionGroup{int count,missions;bool ready;int getNumUnits()const{return count;}void pushMission(int m){assert(m==MISSION_SKIP);++missions;ready=false;}};
struct CvUnitAI{CvSelectionGroup group;int flags,work,rank,limit,splits;
 CvUnitAI():flags(0),work(0),rank(2),limit(1),splits(0){group.count=21;group.missions=0;group.ready=true;}
 CvSelectionGroup*getGroup(){return &group;}
 bool isHurt()const{return flags&1;}bool isDead()const{return flags&2;}bool isInBattle()const{return flags&4;}
 bool isCargo()const{return flags&8;}bool hasCargo()const{return flags&16;}bool isSpy()const{return flags&32;}
 bool hasMoved()const{return flags&64;}bool isInhibitSplit()const{return flags&128;}bool hasCannotMergeSplit()const{return flags&256;}
 int baseWorkRate()const{return work;}int groupRank()const{return rank;}int eraGroupSplitLimit()const{return limit;}
 bool canSplit()const;void doSplit(){++splits;group.ready=false;}
 void before();void after();};
'''
cpp+=function(unit,'bool CvUnit::canSplit(').replace('CvUnit::','CvUnitAI::',1)+'\n'
for text,name in [(old,'before'),(new,'after')]:cpp+='void CvUnitAI::'+name+'(){'+start+text.split(start,1)[1]+'\n'
cpp+=r'''
int main(){unsigned cases=0,oldIdle=0,validSplits=0;
 for(int sm=0;sm<2;++sm)for(int count=1;count<=100;++count)for(int flags=0;flags<512;++flags)for(int rank=1;rank<=2;++rank){
  GC.game.sm=sm!=0;CvUnitAI a;a.group.count=count;a.flags=flags;a.rank=rank;a.work=(count%13==0)?1:0;CvUnitAI b=a;
  a.before();b.after();++cases;if(a.splits)++validSplits;
  if(a.group.ready){++oldIdle;assert(!a.group.missions&&!a.splits);assert(!b.group.ready&&b.group.missions==1&&!b.splits);}
  else assert(a.group.missions==b.group.missions&&a.splits==b.splits&&a.group.ready==b.group.ready);
 }
 assert(validSplits>0);
 GC.game.sm=false;CvUnitAI oldUnit,newUnit;int before=0,after=0;
 while(oldUnit.group.ready&&before<50){oldUnit.before();++before;}
 while(newUnit.group.ready&&after<50){newUnit.after();++after;}
 assert(before==50&&after==1&&newUnit.group.missions==1);
 printf("PASS %u actual tail/eligibility cases; %u previous no-action returns now use the existing skip. Valid split and ordinary wait unchanged. Oversized non-Size-Matters group evaluations 50 -> 1. Earlier city-defense priorities unchanged. No cache or save fields.\n",cases,oldIdle);
}
'''
compile_and_run(cpp,'city_defense_split_fallback')
