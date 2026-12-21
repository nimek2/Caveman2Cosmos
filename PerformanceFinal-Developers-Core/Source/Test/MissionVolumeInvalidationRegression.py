"""Actual volume setters and targeted invalidation; actual group delta expressions."""
import subprocess,re
from NativeRegression import ROOT,function,compile_and_run
implementation=subprocess.check_output(['git','log','-1','--format=%H','-S','pLoopUnit ? -pLoopUnit->SMCargoVolume()','--','Sources/CvSelectionGroup.cpp'],cwd=ROOT,text=True).strip()
BASE=implementation+'^' if implementation else 'HEAD'
before=subprocess.check_output(['git','show',BASE+':Sources/CvUnit.cpp'],cwd=ROOT).decode('latin1')
unit=(ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
group=(ROOT/'Sources/CvSelectionGroup.cpp').read_text(encoding='latin1')
oldgroup=subprocess.check_output(['git','show',BASE+':Sources/CvSelectionGroup.cpp'],cwd=ROOT).decode('latin1')
assert group.replace('AI_noteSizeChange(1, pUnit->SMCargoVolume());','AI_noteSizeChange(1, pUnit->getCargoVolume());',1).replace('AI_noteSizeChange(-1, pLoopUnit ? -pLoopUnit->SMCargoVolume() : 0);','AI_noteSizeChange(-1, pLoopUnit ? pLoopUnit->getCargoVolume() : 0);',1)==oldgroup
add=re.search(r'AI_noteSizeChange\(1,[^;]+;',group)[0]
remove=re.search(r'AI_noteSizeChange\(-1,[^;]+;',group)[0]
methods='\n'.join(function(unit,s)for s in ['void CvUnit::invalidateMissionTargetVolume(', 'void CvUnit::setCargoVolume(', 'void CvUnit::setSMCargoVolume(', 'void CvUnit::SMchangeCargo(', 'void CvUnit::setNewDomainCargo(', 'void CvUnit::setNewSpecialCargo('])
invalidate=function((ROOT/'Sources/CvPlayerAI.cpp').read_text(encoding='latin1'),'void CvPlayerAI::AI_invalidateMissionTargetCache(')
fixture=r'''
#include <map>
#include <algorithm>
#include <cassert>
#include <cstdio>
#define NULL 0
#define PROFILE_EXTRA_FUNC()
#define FAssertOptionRecalcMsg(a,b,c) assert(b)
#define GET_PLAYER(x) players[x]
typedef int MissionAITypes;typedef int DomainTypes;typedef int SpecialUnitTypes;
const int NO_PLAYER=-1,NO_MISSIONAI=-1,GAMEOPTION_COMBAT_SIZE_MATTERS=1,NO_DOMAIN=-1,NO_SPECIALUNIT=-1;
struct Game{bool final,sm;bool isFinalInitialized()const{return final;}bool isOption(int)const{return sm;}}game;
struct Globals{Game&getGame(){return game;}int getSIZE_MATTERS_MOST_VOLUMETRIC_MULTIPLIER()const{return 10;}}GC;
struct CvPlayerAI{mutable std::map<int,int>m_missionTargetCache;void AI_invalidateMissionTargetCache(int)const;}players[2];
INVALIDATE
struct CvSelectionGroup{int mission;int AI_getMissionAIType()const{return mission;}};
struct CvUnit{int owner,m_iSMCargoVolume,m_iSMCargo,m_eNewDomainCargo,m_eNewSpecialCargo,base,rank;CvSelectionGroup*group;mutable int groupReads;
 int getOwner()const{return owner;}const CvSelectionGroup*getGroup()const{++groupReads;return group;}
 bool isCarrier()const{return m_eNewDomainCargo!=-1||m_eNewSpecialCargo!=-1;}int SMgetCargo()const{return m_iSMCargo;}
 int getCargoVolume()const{return m_iSMCargoVolume;}int getSMCargoVolumeBase()const{return base;}int getSizeMattersSpacialOffsetValue()const{return rank;}
 int applySMRank(int value,int offset,int)const{return value+offset;}
 int SMCargoVolume()const{return !game.sm?0:std::max(1,m_iSMCargoVolume==0?base:m_iSMCargoVolume)+(isCarrier()?m_iSMCargo:0);}
 void invalidateMissionTargetVolume()const;void setCargoVolume(int);void setSMCargoVolume();void SMchangeCargo(int);void setNewDomainCargo(int);void setNewSpecialCargo(int);
};
METHODS
int countDelta,volumeDelta;void AI_noteSizeChange(int n,int v){countDelta+=n;volumeDelta+=v;}
void add(CvUnit*pUnit){ADD}
void removeUnit(CvUnit*pLoopUnit){REMOVE}
void reset(){for(int p=0;p<2;++p){players[p].m_missionTargetCache.clear();players[p].m_missionTargetCache[2]=99;players[p].m_missionTargetCache[3]=88;}}
int main(){int cases=0;for(int sm=0;sm<2;++sm)for(int final=0;final<2;++final)for(int owner=-1;owner<2;++owner)for(int hasGroup=0;hasGroup<2;++hasGroup)for(int mission=-1;mission<=3;++mission)for(int carrier=0;carrier<2;++carrier){
 CvSelectionGroup group;group.mission=mission;CvUnit u;u.owner=owner;u.group=hasGroup?&group:NULL;u.m_iSMCargoVolume=100;u.base=100;u.rank=7;u.m_iSMCargo=20;u.m_eNewDomainCargo=carrier?1:-1;u.m_eNewSpecialCargo=-1;u.groupReads=0;game.sm=sm!=0;game.final=final!=0;
 bool erase=sm&&final&&owner>=0&&hasGroup&&mission==2;
 reset();u.setCargoVolume(103);assert(u.getCargoVolume()==103);if(owner>=0){assert((players[owner].m_missionTargetCache.count(2)==0)==erase);assert((players[owner].m_missionTargetCache.count(3)==0)==bool(sm&&final&&hasGroup&&mission==3));}
 reset();u.setCargoVolume(103);if(owner>=0)assert(players[owner].m_missionTargetCache.count(2)==1);
 reset();u.setSMCargoVolume();assert(u.getCargoVolume()==107);if(owner>=0)assert((players[owner].m_missionTargetCache.count(2)==0)==erase);
 reset();u.SMchangeCargo(1);assert(u.SMgetCargo()==21);if(owner>=0)assert((players[owner].m_missionTargetCache.count(2)==0)==(erase&&carrier));
 reset();u.setNewSpecialCargo(3);if(owner>=0)assert((players[owner].m_missionTargetCache.count(2)==0)==erase);
 reset();u.setNewDomainCargo(4);if(owner>=0)assert((players[owner].m_missionTargetCache.count(2)==0)==erase);
 countDelta=volumeDelta=0;int current=u.SMCargoVolume();add(&u);assert(countDelta==1&&volumeDelta==current);removeUnit(&u);assert(countDelta==0&&volumeDelta==0);removeUnit(NULL);assert(countDelta==-1&&volumeDelta==0);
 if(!sm||!final||owner<0)assert(u.groupReads==0);++cases;
 }
 printf("PASS %d actual setter/invalidation worlds plus real add/remove delta expressions: Size Matters on/off, loaded carriers, resizing, no owner/group/mission, unchanged values; other mission maps preserved\n",cases);
}
'''.replace('INVALIDATE',invalidate).replace('METHODS',methods).replace('ADD',add).replace('REMOVE',remove)
compile_and_run(fixture,'mission_volume_invalidation')
