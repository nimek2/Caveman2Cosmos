"""Exercise the real nearby-first healing policy and its full-range fallback."""
import subprocess,re
from NativeRegression import ROOT, function, compile_and_run
source=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <algorithm>
#include <cstdlib>
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
#define GET_PLAYER(x) player
namespace NavalCommitment {enum {REPAIR};}
enum {MISSION_MOVE_TO};
int stepDistance(int x,int y,int a,int b){return std::max(abs(x-a),abs(y-b));}
struct CvPlot {int id,pop,turns;bool town,valid,enter,reachable;
 CvPlot():id(0),pop(1),turns(1),town(false),valid(true),enter(true),reachable(true){}
 bool isCity(bool=true)const{return town;}int getX()const{return id;}int getY()const{return 0;}};
struct CvCity {CvPlot tile;CvPlot* plot()const{return const_cast<CvPlot*>(&tile);}int getPopulation()const{return tile.pop;}};
struct Player{std::vector<const CvCity*> towns;const std::vector<const CvCity*>& cities()const{return towns;}} player;
struct Group{int selected;Group():selected(-1){}bool pushMissionInternal(int,int x,int){selected=x;return true;}};
enum {DOMAIN_LAND=0,DOMAIN_SEA=1,DOMAIN_AIR=2};
struct CvUnitAI {bool human,nearSuccess,farSuccess;int domain;std::vector<int> calls;
 CvPlot origin;Group group;CvPlot* end;
 CvUnitAI():end(NULL){}const CvPlot* plot()const{return &origin;}int getOwner()const{return 0;}
 int getX()const{return 0;}int getY()const{return 0;}int AI_searchRange(int)const{return 5;}
 bool AI_plotValid(const CvPlot* p)const{return p->valid;}bool canEnterPlot(const CvPlot* p)const{return p->enter;}
 bool atPlot(const CvPlot* p)const{return p==&origin;}CvPlot* getPathEndTurnPlot()const{return end;}
 Group* getGroup(){return &group;}
 bool generatePath(CvPlot* p,int,bool,int* turns,int limit){if(!p->reachable||p->turns>limit)return false;*turns=p->turns;end=p;return true;}
 bool isHuman()const{return human;}int getDomainType()const{return domain;}
 bool AI_safety(int range){calls.push_back(range);return range==1?nearSuccess:farSuccess;}
 bool AI_moveIntoCity(int range){return AI_safety(range);}
 bool AI_healingSafety(int);
 bool AI_healingCity();
 void AI_rememberNavalCommitment(int,const CvPlot*){}
};
'''+(ROOT/'Sources/NavalRefugePathLimit.h').read_text().replace('#pragma once','')+function(source,'bool CvUnitAI::AI_healingSafety(')+function(source,'bool CvUnitAI::AI_healingCity(')+r'''
int main(){int cases=0;
 for(int human=0;human<2;++human)for(int domain=0;domain<3;++domain)
 for(int range=0;range<20;++range)for(int near=0;near<2;++near)for(int far=0;far<2;++far){
  CvUnitAI unit;unit.human=human!=0;unit.domain=domain;unit.nearSuccess=near!=0;unit.farSuccess=far!=0;
  bool result=unit.AI_healingSafety(range);bool quick=!human&&domain==DOMAIN_SEA&&range>1;
  if(quick){assert(unit.calls[0]==1);if(near){assert(result&&unit.calls.size()==1);}else{assert(unit.calls.size()==2&&unit.calls[1]==range&&result==(far!=0));}}
  else {assert(unit.calls.size()==1&&unit.calls[0]==range&&result==(range==1?(near!=0):(far!=0)));}
  ++cases;
 }
 for(int human=0;human<2;++human)for(int domain=0;domain<3;++domain)for(int near=0;near<2;++near)for(int far=0;far<2;++far){
  CvUnitAI unit;unit.human=human!=0;unit.domain=domain;unit.nearSuccess=near!=0;unit.farSuccess=far!=0;
  bool result=unit.AI_healingCity();
  if(!human&&domain==DOMAIN_SEA){assert(unit.calls[0]==1);assert(result==(near||far));if(!near)assert(unit.calls.size()==2&&unit.calls[1]==2);}
  else assert(unit.calls.size()==1&&unit.calls[0]==2&&result==(far!=0));
  ++cases;
 }
 // The new owned-refuge preflight must never claim an unreachable or invalid port.
 for(int mask=0;mask<512;++mask){CvCity cities[3];player.towns.clear();
  for(int i=0;i<3;++i){cities[i].tile.id=i+1;cities[i].tile.pop=2+i;cities[i].tile.valid=(mask&(1<<(3*i)))!=0;
   cities[i].tile.enter=(mask&(1<<(3*i+1)))!=0;cities[i].tile.reachable=(mask&(1<<(3*i+2)))!=0;player.towns.push_back(&cities[i]);}
  CvUnitAI unit;unit.human=false;unit.domain=DOMAIN_SEA;unit.nearSuccess=unit.farSuccess=false;
  int expected=-1;for(int i=0;i<3;++i)if(cities[i].tile.valid&&cities[i].tile.enter&&cities[i].tile.reachable)expected=i+1;
  bool result=unit.AI_healingCity();assert(result==(expected>=0));assert(unit.group.selected==expected);
  if(expected>=0)assert(unit.calls.empty());else assert(unit.calls.size()==2);
  ++cases;
 }
 CvCity blocked;blocked.tile.id=2;blocked.tile.turns=2;player.towns.clear();player.towns.push_back(&blocked);
 CvUnitAI far;far.human=false;far.domain=DOMAIN_SEA;far.nearSuccess=false;far.farSuccess=true;
 assert(far.AI_healingCity()&&far.calls.size()==2&&far.group.selected==-1);
 blocked.tile.turns=1;blocked.tile.id=6;far.calls.clear();assert(far.AI_healingCity()&&far.calls.size()==2);
 player.towns.clear();
 printf("PASS %d actual policy decisions: owned one-turn port preflight; unsafe/blocked/distant ports retain full fallback; human/land/air unchanged\n",cases);
}
'''
if __name__=='__main__':
    old=subprocess.check_output(['git','show','1fe51cf7d:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
    body = re.sub(r'#ifdef _DEBUG\s*(OutputDebugString\([^\n]+\);)\s*#endif',r'\1',function(source,'bool CvUnitAI::AI_heal('))
    def tokens(s): return re.findall(r'\w+|[^\s]',re.sub(r'//[^\n]*|/\*.*?\*/','',s,flags=re.S))
    legacy = tokens(body.replace('AI_healingSafety(iMaxPath)','AI_safety(iMaxPath)').replace('AI_healingCity()','AI_moveIntoCity(2)'))==tokens(function(old,'bool CvUnitAI::AI_heal('))
    if not legacy:
        # Later work deliberately avoids unused split candidates/repeated naval
        # attempts. Its actual-function differential test owns that contract.
        import NavalHealingWorkReuseRegression
    compile_and_run(fixture,'naval_healing_safety')
