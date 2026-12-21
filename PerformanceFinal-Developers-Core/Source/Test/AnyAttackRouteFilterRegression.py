"""Execute the actual direct attack route helper and compare selected targets."""
from NativeRegression import ROOT, compile_and_run, function

source = (ROOT / 'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
helper = function(source, 'CvPlot* CvUnitAI::AI_anyAttackDirectEndTurn(')
selector = function(source, 'bool CvUnitAI::AI_anyAttack(')
assert selector.index('else if (bFollow)') < selector.index('endTurnPlot = AI_anyAttackDirectEndTurn')
assert selector.index('endTurnPlot = assaultPaths->endTurnPlot') < selector.index('endTurnPlot = AI_anyAttackDirectEndTurn')
fixture = r'''
#include <cassert>
#include <cstdio>
#define AI_PERF_SCOPE(x)
#define AI_PERF_COUNT(x,y)
enum{DOMAIN_LAND,DOMAIN_SEA,DOMAIN_AIR};
struct CvPlot{
 int value,neededTurns,lowerBound;
 bool linked,clearPath;
 CvPlot* end;
};
struct CvUnitAI{
 int domain;
 bool cargo,human,allTerrain;
 mutable int paths,landChecks,timeChecks;
 mutable CvPlot* end;
 int getDomainType()const{return domain;}
 bool isCargo()const{return cargo;}
 bool isHuman()const{return human;}
 bool limited()const{return domain==DOMAIN_LAND && !cargo && !human && !allTerrain;}
 bool generatePath(CvPlot* plot,int flags,bool reuse,int* turns,int range)const{
  assert(flags==0&&reuse);++paths;
  if(turns)*turns=plot->neededTurns;
  if((limited()&&!plot->linked)||plot->neededTurns>range||!plot->clearPath)return false;
  end=plot->end;
  return true;
 }
 CvPlot* getPathEndTurnPlot()const{return end;}
 CvPlot* AI_anyAttackDirectEndTurn(CvPlot* target,int range)const;
};
namespace UnitTravelConnectivity {
 bool landUnitCanReach(const CvUnitAI* unit,const CvPlot* plot,bool physical){
  assert(physical);++unit->landChecks;
  return !unit->limited()||plot->linked;
 }
}
namespace ContractTravel {
 bool mayArrive(const CvUnitAI* unit,const CvPlot* plot,int range){
  ++unit->timeChecks;
  return !unit->limited()||plot->lowerBound<=range;
 }
}
HELPER
unsigned seed=431011;
int draw(int n){seed=1664525u*seed+1013904223u;return (seed>>12)%n;}
int main(){
 long original=0,filtered=0,landRejects=0,timeRejects=0;
 for(int n=0;n<35000;++n){
  CvUnitAI a={n%3,n%5==0,n%7==0,n%11==0,0,0,0,NULL};
  CvUnitAI b=a;
  const int range=1+draw(4);
  CvPlot targets[12], intermediate;
  int oldBest=0,newBest=0;CvPlot *oldEnd=NULL,*newEnd=NULL,*oldTarget=NULL,*newTarget=NULL;
  for(int j=0;j<12;++j){
   CvPlot& p=targets[j];
   p.value=draw(17);p.lowerBound=draw(5);p.neededTurns=p.lowerBound+draw(4);
   p.linked=draw(5)!=0;p.clearPath=draw(5)!=0;p.end=draw(4)==0?&intermediate:&p;
   if(p.value>oldBest&&a.generatePath(&p,0,true,NULL,range)){
    oldBest=p.value;oldEnd=a.getPathEndTurnPlot();oldTarget=&p;
   }
   if(p.value>newBest){
    int paths=b.paths,timeChecks=b.timeChecks;
    if(CvPlot* end=b.AI_anyAttackDirectEndTurn(&p,range)){
     newBest=p.value;newEnd=end;newTarget=&p;
    }
    if(b.paths==paths){
     assert(b.limited());
     if(!p.linked){assert(b.timeChecks==timeChecks);++landRejects;}
     else {assert(p.lowerBound>range);++timeRejects;}
    }
   }
   assert(oldBest==newBest&&oldEnd==newEnd&&oldTarget==newTarget);
  }
  if(!b.limited())assert(a.paths==b.paths);
  if(b.domain!=DOMAIN_LAND||b.cargo||b.human)assert(b.landChecks==0&&b.timeChecks==0);
  original+=a.paths;filtered+=b.paths;
 }
 assert(landRejects>0&&timeRejects>0&&original-filtered==landRejects+timeRejects);
 printf("PASS 35000 unchanged direct attack choices; path calls %ld -> %ld (%ld land, %ld time skips)\n",original,filtered,landRejects,timeRejects);
}
'''
compile_and_run(fixture.replace('HELPER', helper), 'AnyAttackRouteFilterRegression')
