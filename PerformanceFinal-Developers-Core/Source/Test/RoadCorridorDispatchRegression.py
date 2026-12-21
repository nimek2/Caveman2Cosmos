"""Actual dispatcher: normal path legality, fallback and restricted-tree lifetime."""
from NativeRegression import ROOT, function, compile_and_run

body = function((ROOT/'Sources/CvPathGenerator.cpp').read_text(encoding='latin1'),
                'bool CvPathGenerator::generatePath(')
fixture = r'''
#include <cassert>
#include <cstdio>
#include <algorithm>
typedef unsigned uint32_t;
enum{DOMAIN_LAND,DOMAIN_SEA,DOMAIN_AIR,MOVE_DECLARE_WAR=1,MOVE_THROUGH_ENEMY=2,MOVE_DIRECT_ATTACK=4,SIGNIFICANT_PATHING_FLAGS=255};
struct CvPlot{int x,area;int getX()const{return x;}int getY()const{return 0;}int getArea()const{return area;}};
int stepDistance(int a,int,int b,int){return abs(a-b);}
struct CvSelectionGroup{bool human,head,reusable;int domain;
 const void* getHeadUnit()const{return head?this:NULL;}bool isHuman()const{return human;}int getDomainType()const{return domain;}};
struct CvMap{int plotNum(int x,int)const{return x;}};
struct OwnedRoadGraph{OwnedRoadGraph(CvMap*,const CvSelectionGroup*){}};
struct Guide{bool found;int queries;bool build(const OwnedRoadGraph&,int,int){++queries;return found;}};
#include "PathDestinationCheck.h"
bool valid(const CvSelectionGroup*,int,int,int,bool& war){war=false;return true;}
struct CvPathGenerator{
 CvMap map;CvMap* m_map;Guide m_roadCorridor;bool m_limitRoadCorridor,restrictedResult;
 int resets,calls;bool restricted[2];bool(*m_TerminusValidFunc)(const CvSelectionGroup*,int,int,int,bool&);
 CvPathGenerator():m_map(&map),m_limitRoadCorridor(false),restrictedResult(false),resets(0),calls(0),m_TerminusValidFunc(valid){m_roadCorridor.queries=0;}
 bool groupMatches(const CvSelectionGroup* g,int,uint32_t&){return g->reusable;}
 void reset(){++resets;}
 bool generatePathInternal(const CvPlot*,const CvPlot*,CvSelectionGroup*,int,int,int){
  assert(calls<2);restricted[calls++]=m_limitRoadCorridor;return m_limitRoadCorridor?restrictedResult:true;}
 bool generatePath(const CvPlot*,const CvPlot*,CvSelectionGroup*,int,int,int);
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
compile_and_run(fixture.replace('BODY', body), 'road_route_choice')
