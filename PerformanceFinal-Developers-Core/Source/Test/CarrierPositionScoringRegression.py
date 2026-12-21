"""Compare actual carrier scores to the pinned pre-optimization scoring block."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
s=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
score=function(s,'int CvUnitAI::AI_carrierPositionValue(')
old=subprocess.check_output(['git','show','624f781810abecb9e52b299fc348d68feeae6a5c:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1').replace('\r\n','\n')
legacy=function(old,'bool CvUnitAI::AI_carrierSeaTransport()')
a=legacy.index('int iValue = 0;');b=legacy.index('if (iValue > 0)',a)
legacyScore='int CvUnitAI::legacyScore(const CvPlot* pLoopPlot,int iMaxAirRange)const{'+legacy[a:b]+'return iValue;}'
current=function(s,'bool CvUnitAI::AI_carrierSeaTransport()')
tail='\tif ((pBestPlot != NULL) && (pBestCarrierPlot != NULL))'
assert current[current.index(tail):]==legacy[legacy.index(tail):]
assert 'targetValues.assign(GC.getMap().numPlots()' in score
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
enum {NO_IMPROVEMENT=-1,PUF_canDefend=0,MISSIONAI_ASSAULT=1};
static long eligibility=0,cityQueries=0,defenderQueries=0;
int plotDistance(int a,int b,int c,int d){return std::max(abs(a-c),abs(b-d));}
struct CvPlot {int x,y,improvement,defenders;bool npc,city,potential;std::vector<const CvPlot*> targets;
 int getX()const{return x;}int getY()const{return y;}bool isNPC()const{return npc;}bool isCity()const{return city;}
 int getImprovementType()const{return improvement;}int plotCount(int,int,int,void*,int)const{++defenderQueries;return defenders;}
 const std::vector<const CvPlot*>&rect(int,int)const{return targets;}};
struct Group{};
struct Player {int support;int AI_plotTargetMissionAIs(const CvPlot*,int,const Group*,int)const{++cityQueries;return support;}}player;
#define GET_PLAYER(x) player
struct Map {int numPlots()const{return 64;}int plotNum(int x,int y)const{return x+y*8;}};
struct Globals {Map map;Map&getMap(){return map;}}GC;
struct CvUnitAI {Group group;int getOwner()const{return 0;}const Group*getGroup()const{return &group;}
 bool potentialWarAction(const CvPlot*p)const{++eligibility;return p->potential;}
 int AI_carrierPositionValue(const CvPlot*,int,std::vector<std::pair<int,int> >&)const;
 int legacyScore(const CvPlot*,int)const;};
'''+score+'\n'+legacyScore+r'''
int main(){CvUnitAI u;CvPlot plots[64];long cases=0,oldQueries=0,newQueries=0;
 for(int n=0;n<64;++n){plots[n].x=n%8;plots[n].y=n/8;for(int k=0;k<64;++k)plots[n].targets.push_back(&plots[k]);}
 for(int state=0;state<256;++state){
  for(int n=0;n<64;++n){CvPlot&p=plots[n];p.npc=(n+state)%3==0;p.potential=(n+state)%4!=0;p.city=(n+state)%7==0;p.improvement=(n+state)%5==0?1:-1;p.defenders=(n+state)%6;}
  player.support=state%5;
  for(int range=1;range<=8;++range){
   std::vector<std::pair<int,int> >memo(64,std::make_pair(-1,-1));int expected[64];eligibility=cityQueries=defenderQueries=0;
   for(int n=0;n<64;++n)expected[n]=u.legacyScore(&plots[n],range);
   oldQueries+=cityQueries+defenderQueries;eligibility=cityQueries=defenderQueries=0;
   for(int n=0;n<64;++n){assert(u.AI_carrierPositionValue(&plots[n],range,memo)==expected[n]);++cases;}
   newQueries+=cityQueries+defenderQueries;
  }
 }
 assert(newQueries<oldQueries/3);
 // A new decision receives an empty memo: changes to support, defenders and
 // eligibility are live, rather than being retained into the next decision.
 for(int mutation=0;mutation<32;++mutation){
  for(int n=0;n<64;++n){plots[n].npc=(mutation&1)!=0;plots[n].potential=(mutation&2)!=0;plots[n].city=(mutation&4)!=0;plots[n].improvement=(mutation&8)?2:-1;plots[n].defenders=(mutation&16)?50:0;}
  player.support=mutation;std::vector<std::pair<int,int> >memo(64,std::make_pair(-1,-1));
  for(int n=0;n<64;++n){assert(u.AI_carrierPositionValue(&plots[n],5,memo)==u.legacyScore(&plots[n],5));++cases;}
 }
 printf("PASS %ld actual carrier scores match the legacy selection values across overlapping ranges and fresh-decision mutations; city-support/defender queries %ld -> %ld; existing aircraft/mission dispatch identical\n",cases,oldQueries,newQueries);
}
'''
if __name__=='__main__':compile_and_run(fixture,'carrier_position_scoring')
