"""Actual road dispatcher and scoped preflight; no retained tree is reset on rejection."""
from NativeRegression import ROOT, function, compile_and_run

fixture=r'''
#include <cassert>
#include <cstdio>
#include <algorithm>
#include <vector>
#include "StagingPathSearch.h"
#define TRANSIT_PROFILE(x)
#define TRANSIT_EVENT(x,y)
#define roadCorridorsEnabled() true
#define PATH_OPP_ELEMENT(x)
#define PATH_OPP_COUNT(x,y)
typedef unsigned uint32_t;
enum{DOMAIN_LAND,DOMAIN_SEA,DOMAIN_AIR,MOVE_DECLARE_WAR=1,MOVE_THROUGH_ENEMY=2,MOVE_DIRECT_ATTACK=4,SIGNIFICANT_PATHING_FLAGS=255};
struct CvPlot{int x,area;int getX()const{return x;}int getY()const{return 0;}int getArea()const{return area;}int getOwner()const{return 0;}bool isWater()const{return false;}};
int stepDistance(int a,int,int b,int){return abs(a-b);}
struct CvSelectionGroup{bool human,head,reusable;int domain;
 const void* getHeadUnit()const{return head?this:NULL;}bool isHuman()const{return human;}int getDomainType()const{return domain;}int getOwner()const{return 0;}bool AI_isControlled()const{return true;}bool canFight()const{return true;}};
struct CvMap{int plotNum(int x,int)const{return x;}static bool settlementTransitEnabled(){return false;}int settlementTransitCorridor(int,const CvPlot&,const CvPlot&,std::vector<int>&){return 0;}unsigned settlementTransitRevision(int){return 1;}};
struct Globals{CvMap map;CvMap& getMap(){return map;}}GC;
struct OwnedRoadGraph{OwnedRoadGraph(CvMap*,const CvSelectionGroup*){}};
struct Guide{bool found;int queries;bool build(const OwnedRoadGraph&,int,int){++queries;return found;}bool buildFromPlots(const OwnedRoadGraph&,const std::vector<int>&){return false;}};
bool valid(const CvSelectionGroup*,int,int,int,bool& war){war=false;return true;}
struct CvPathGenerator{
 CvMap map;CvMap* m_map;Guide m_roadCorridor;bool m_limitRoadCorridor,restrictedResult;
 int resets,calls;bool restricted[2];bool(*m_TerminusValidFunc)(const CvSelectionGroup*,int,int,int,bool&);
 CvPathGenerator():m_map(&map),m_limitRoadCorridor(false),restrictedResult(false),resets(0),calls(0),m_TerminusValidFunc(valid){m_roadCorridor.queries=0;}
 bool groupMatches(const CvSelectionGroup* g,int,uint32_t&){return g->reusable;}
 void reset(){++resets;}
 bool generatePathInternal(const CvPlot*,const CvPlot*,CvSelectionGroup*,int,int,int){
  assert(calls<2);restricted[calls++]=m_limitRoadCorridor;return m_limitRoadCorridor?restrictedResult:true;}
 bool generatePath(const CvPlot*,const CvPlot*,CvSelectionGroup*,int,int,int,PathWorkBudget* = NULL);
};
BODY
int main(){int cases=0;
 for(int human=0;human<2;++human)for(int domain=0;domain<3;++domain)for(int head=0;head<2;++head)
 for(int same=0;same<2;++same)for(int near=0;near<2;++near)for(int shortRequest=0;shortRequest<2;++shortRequest)
 for(int reuse=0;reuse<2;++reuse)for(int flags=0;flags<8;++flags)for(int guide=0;guide<2;++guide)for(int found=0;found<2;++found){
  CvPathGenerator p;CvSelectionGroup g;g.human=human!=0;g.head=head!=0;g.reusable=reuse!=0;g.domain=domain;
  CvPlot a,b;a.x=0;b.x=near?12:30;a.area=1;b.area=same?1:2;p.m_roadCorridor.found=guide!=0;p.restrictedResult=found!=0;
  assert(p.generatePath(&a,&b,&g,flags,shortRequest?1:20,87));
  const bool eligible=!human&&domain==DOMAIN_LAND&&head&&same&&!near&&!shortRequest&&!reuse&&flags==0;
  assert(p.m_roadCorridor.queries==int(eligible));
  assert(!p.m_limitRoadCorridor);
  const bool restricted=eligible&&guide;
  assert(p.restricted[0]==restricted&&p.resets==(restricted?2:0));
  assert(p.calls==(restricted&&!found?2:1));if(p.calls==2)assert(!p.restricted[1]);++cases;
 }
 printf("PASS: %d actual road dispatch combinations; exact fallback, reuse and movement gates, no restricted tree leaks\n",cases);
}
'''
fixture=fixture.replace('bool valid(const CvSelectionGroup*,int,int,int,bool& war){war=false;return true;}',
 '''bool destinationValid=true,destinationWar=false;int validations=0;
bool valid(const CvSelectionGroup*,int,int,int,bool& war){++validations;war=destinationWar;return destinationValid;}
#include "PathDestinationCheck.h"''')
fixture=fixture.replace('bool generatePathInternal(const CvPlot*,const CvPlot*,CvSelectionGroup*,int,int,int)',
 'bool generatePathInternal(const CvPlot*,const CvPlot* to,CvSelectionGroup* g,int flags,int,int,int,PathWorkBudget*)')
fixture=fixture.replace('assert(calls<2);restricted[calls++]=m_limitRoadCorridor;',
 'assert(calls<2);restricted[calls++]=m_limitRoadCorridor;bool war=false;if(!PathDestinationCheck::validate(this,g,to->getX(),to->getY(),flags,m_TerminusValidFunc,war))return false;')
extra=r'''
 CvSelectionGroup g;g.human=false;g.head=true;g.reusable=false;g.domain=DOMAIN_LAND;
 CvPlot a,b;a.x=0;b.x=30;a.area=b.area=1;
 for(int allowed=0;allowed<2;++allowed)for(int war=0;war<2;++war)for(int found=0;found<2;++found){
  CvPathGenerator p;p.m_roadCorridor.found=true;p.restrictedResult=found!=0;
  destinationValid=allowed!=0;destinationWar=war!=0;validations=0;
  assert(p.generatePath(&a,&b,&g,0,20,87)==(allowed!=0));
  assert(validations==1);assert(p.m_roadCorridor.queries==(allowed&&!war?1:0));
  assert(p.resets==(allowed&&!war?2:0));assert(!p.m_limitRoadCorridor);
 }
 destinationValid=true;destinationWar=false;validations=0;int identity=0;bool war=false;
 {PathDestinationCheck outer(&identity,&g,30,0,0,valid);
  assert(PathDestinationCheck::validate(&identity,&g,30,0,0,valid,war)&&validations==1);
  assert(PathDestinationCheck::validate(&identity,&g,30,0,1,valid,war)&&validations==2);
  {destinationValid=false;PathDestinationCheck nested(&identity,&g,30,0,0,valid);
   assert(!PathDestinationCheck::validate(&identity,&g,30,0,0,valid,war));}
  assert(PathDestinationCheck::validate(&identity,&g,30,0,0,valid,war));
 }
 destinationValid=false;assert(!PathDestinationCheck::validate(&identity,&g,30,0,0,valid,war));
 puts("PASS: one native destination validation per guided call/fallback, illegal/war goals bypass BFS/reset, nested keys and expiration");
'''
fixture=fixture.replace(' printf("PASS:',extra+'\n printf("PASS:',1)
body=function((ROOT/'Sources/CvPathGenerator.cpp').read_text(encoding='latin1'),
 'bool CvPathGenerator::generatePath(').replace('CvPathGenerator::generateRoadPath(', 'CvPathGenerator::generatePath(')
compile_and_run(fixture.replace('BODY',body),'PathDestinationPreflightRegression')
