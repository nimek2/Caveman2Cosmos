"""Compare actual city methods with their former plotCount/plotStrength calls."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

BASE = '1016e0cde43f9ad068e8522b24fa94bbf45479b4'
old = subprocess.check_output(['git', 'show', BASE+':Sources/CvCityAI.cpp'], cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvCityAI.cpp').read_text(encoding='latin1')
plot = (ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1')
utils = (ROOT/'Sources/CvGameCoreUtils.cpp').read_text(encoding='latin1')
fixture = r'''
#include <vector>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
typedef int PlayerTypes;typedef int TeamTypes;typedef int UnitValueFlags;typedef int UnitAITypes;
enum{NO_PLAYER=-1,NO_TEAM=-1,UNITVALUE_FLAGS_DEFENSIVE=1,UNITAI_ATTACK_CITY=2,UNITAI_ATTACK=3};
struct CvCityAI;typedef CvCityAI CvCity;
static long cityLookups=0,unitChecks=0,scans=0,headLookups=0;
struct IDInfo{int eOwner,iID;};template<class T>struct CLLNode{T m_data;};
struct CvUnit;CvUnit* registry[3][400];
CvUnit* getUnit(const IDInfo& id){++headLookups;return id.eOwner>=0&&id.eOwner<3&&id.iID>=0&&id.iID<400?registry[id.eOwner][id.iID]:NULL;}
struct Group{int city;bool missing;CLLNode<IDInfo> head;
 const CLLNode<IDInfo>* headUnitNode()const{return missing?NULL:&head;}
 bool AI_isCityGarrison(const CvCityAI*)const;};typedef Group CvSelectionGroup;
struct CvUnit{int id,owner,team,role,value;bool dead,defend,happiness,noBonus;Group group;
 bool isDead()const{return dead;}int getID()const{return id;}bool AI_isCityGarrison(const CvCityAI*)const;int getOwner()const{return owner;}int getTeam()const{return team;}
 bool canDefend()const{++unitChecks;return defend;}bool isMilitaryHappiness()const{return happiness;}
 bool noDefensiveBonus()const{return noBonus;}int AI_getUnitAIType()const{return role;}
 const Group* getGroup()const{return &group;}int AI_genericUnitValueTimes100(int)const{return value;}};
typedef bool(*ConstPlotUnitFunc)(const CvUnit*,int,int,const CvUnit*);
bool PUF_canDefend(const CvUnit*,int,int,const CvUnit*);
bool PUF_isCityGarrison(const CvUnit*,int,int,const CvUnit*);
bool PUF_isMilitaryHappiness(const CvUnit* u,int,int,const CvUnit*){return u->happiness;}
bool PUF_isCityAIType(const CvUnit* u,int,int,const CvUnit*){return u->role==0;}
struct CvPlot{std::vector<const CvPlot*> nearby;std::vector<const CvUnit*> list;
 const std::vector<const CvPlot*>& rect(int,int)const{return nearby;}
 const std::vector<const CvUnit*>& units()const{++scans;return list;}
 const void* headUnitNode()const{return list.empty()?NULL:this;}
 int plotCount(ConstPlotUnitFunc,int=-1,int=-1,const CvUnit* =NULL,PlayerTypes=NO_PLAYER,TeamTypes=NO_TEAM,ConstPlotUnitFunc=NULL,int=-1,int=-1,int=0)const;
 int plotStrength(UnitValueFlags,ConstPlotUnitFunc,int,int,PlayerTypes,TeamTypes,ConstPlotUnitFunc,int,int,int)const;
 int plotStrengthTimes100(UnitValueFlags,ConstPlotUnitFunc,int,int,PlayerTypes,TeamTypes,ConstPlotUnitFunc,int,int,int)const;
};
struct Player{int happy;CvCityAI* cities[8];int getHappyPerMilitaryUnit()const{return happy;}
 CvCityAI* getCity(int id)const{++cityLookups;return id<0?NULL:cities[id];}} players[3];
#define GET_PLAYER(x) players[x]
struct CvCityAI{CvPlot* tile;int owner,id,happy,unhappy;
 CvPlot* plot()const{return tile;}int getOwner()const{return owner;}int getID()const{return id;}
 int happyLevel()const{return happy;}int unhappyLevel(int)const{return unhappy;}
 int AI_neededHappinessDefenders()const;
 bool beforeHappiness(int)const;bool AI_isAdequateHappinessMilitary(int)const;
 int beforeStrength(bool)const;int getGarrisonStrength(bool)const;
};
bool CvUnit::AI_isCityGarrison(const CvCityAI* c)const{return c&&group.city==c->id;}
bool Group::AI_isCityGarrison(const CvCityAI* c)const{const CvUnit* u=missing?NULL:getUnit(head.m_data);return u?u->AI_isCityGarrison(c):false;}
'''
fixture += (ROOT/'Sources/KnownGarrisonHead.h').read_text().replace('#pragma once','')+'\n'
for sig in ('int CvPlot::plotCount(', 'int CvPlot::plotStrength(', 'int CvPlot::plotStrengthTimes100('):
    fixture += function(plot, sig)+'\n'
for sig in ('bool PUF_canDefend(', 'bool PUF_isCityGarrison('):
    fixture += function(utils, sig)+'\n'
fixture += function(old, 'int CvCityAI::AI_neededHappinessDefenders(')+'\n'
for source, before in ((old, True), (new, False)):
    for sig, name in (('bool CvCityAI::AI_isAdequateHappinessMilitary(', 'beforeHappiness'),
                      ('int CvCityAI::getGarrisonStrength(', 'beforeStrength')):
        body = function(source, sig)
        if before: body = body.replace(sig, sig.split('CvCityAI::')[0]+'CvCityAI::'+name+'(')
        fixture += body+'\n'
fixture += r'''
unsigned seed=921;int rnd(int n){seed=1664525*seed+1013904223;return(seed>>8)%n;}
int main(){long cases=0,oldLookups=0,newLookups=0,oldScans=0,newScans=0,oldHeads=0,newHeads=0;
 for(int trial=0;trial<20000;++trial){CvPlot tiles[25];CvUnit units[400];CvCityAI city;
  city.tile=&tiles[0];city.owner=rnd(3);city.id=rnd(8);city.happy=rnd(100)-30;city.unhappy=rnd(80);
  for(int p=0;p<3;++p){players[p].happy=rnd(7)-2;for(int c=0;c<8;++c)players[p].cities[c]=NULL;}
  if(trial%9!=0)players[city.owner].cities[city.id]=&city;
  for(int i=0;i<25;++i)tiles[0].nearby.push_back(&tiles[i]);
  if(trial%3==0)tiles[0].nearby.push_back(&tiles[0]);
  if(trial%7==0)tiles[0].nearby.erase(tiles[0].nearby.begin());
  for(int p=0;p<3;++p)for(int k=0;k<400;++k)registry[p][k]=NULL;
  for(int i=0;i<400;++i){CvUnit& u=units[i];u.id=i;u.owner=rnd(3);registry[u.owner][i]=&u;u.team=rnd(3);u.role=rnd(6);u.value=rnd(50000)-30;
   u.dead=rnd(8)==0;u.defend=rnd(4)!=0;u.happiness=rnd(2)!=0;u.noBonus=rnd(3)==0;u.group.city=rnd(9)-1;u.group.missing=rnd(10)==0;u.group.head.m_data.eOwner=rnd(4)==0?rnd(3):u.owner;u.group.head.m_data.iID=rnd(4)==0?rnd(410):i;tiles[rnd(25)].list.push_back(&u);}
  for(int any=0;any<2;++any){cityLookups=scans=headLookups=0;int a=city.beforeStrength(any!=0);oldHeads+=headLookups;oldLookups+=cityLookups;oldScans+=scans;
   cityLookups=scans=headLookups=0;int b=city.getGarrisonStrength(any!=0);newHeads+=headLookups;newLookups+=cityLookups;newScans+=scans;assert(a==b);++cases;}
  for(int extra=-5;extra<=5;++extra){scans=0;bool a=city.beforeHappiness(extra);oldScans+=scans;
   scans=0;bool b=city.AI_isAdequateHappinessMilitary(extra);newScans+=scans;assert(a==b);if(players[city.owner].happy<=0&&extra==0)assert(scans==0);++cases;}
 }
 assert(newLookups<oldLookups&&newScans<oldScans&&newHeads<oldHeads);
 printf("Head ID resolutions %ld -> %ld; no shared or turn cache\n",oldHeads,newHeads);
 printf("PASS %ld actual city decisions: identical strength/rounding and happiness; foreign/dead units, roles, negative values, offsets, detached cities, wrapped/clipped ranges. City lookups %ld -> %ld; fixture unit-list accessor calls %ld -> %ld\n",cases,oldLookups,newLookups,oldScans,newScans);
}
'''
if __name__ == '__main__': compile_and_run(fixture, 'garrison_scan')
