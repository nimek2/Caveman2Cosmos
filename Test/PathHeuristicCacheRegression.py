"""Run the actual old/new heuristic bodies with VC71 and multiple translation units."""
from pathlib import Path
import os
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
BASELINE='f39ccf6e2'

def heuristic(text):
    start=text.index('int\tNewPathHeuristicFunc(')
    brace=text.index('{',start)
    level=1;end=brace+1
    while level:
        if text[end]=='{':level+=1
        if text[end]=='}':level-=1
        end+=1
    return text[start:end]

old=subprocess.check_output(['git','show',BASELINE+':Sources/CvGameCoreUtils.cpp'],cwd=ROOT).decode('latin1')
old=heuristic(old).replace('NewPathHeuristicFunc','oldHeuristic',1)
new=heuristic((ROOT/'Sources/CvGameCoreUtils.cpp').read_text(encoding='latin1')).replace('NewPathHeuristicFunc','newHeuristic',1)
out=ROOT/'Build/PathHeuristicCacheRegression';out.mkdir(parents=True,exist_ok=True)
prefix=r'''
#include <vector>
#include <algorithm>
#include <climits>
#include <cstdlib>
#include <cstdio>
#include <cassert>
#include "PathHeuristicCache.h"
#define PROFILE_EXTRA_FUNC()
#define PATH_OPP_ELEMENT(e)
#define PATH_OPP_COUNT(c,n)
#define foreach_(decl,seq) for(size_t index=0;index<(seq).size();++index) for(decl=(seq)[index];pLoopUnit;pLoopUnit=NULL)
#define PATH_MOVEMENT_WEIGHT 1000
#define MAX_INT INT_MAX
enum DomainTypes {DOMAIN_SEA,DOMAIN_AIR,DOMAIN_LAND};
typedef int RouteTypes;
const int NO_ROUTE=-1;
unsigned __int64 unitReads=0;
unsigned __int64 routeReads=0;
struct CvUnit {int movement;int maxMoves()const{++unitReads;return movement;}};
struct CvSelectionGroup {
    int domain;std::vector<const CvUnit*> members;
    int getDomainType()const{return domain;}int getHeadOwner()const{return 0;}
    int getNumUnits()const{return (int)members.size();}
    const std::vector<const CvUnit*>& units()const{return members;}
};
int bestRoute=0,routeCost=1;
struct Route {int getMovementCost()const{return routeCost;}};
struct Globals {int getMOVE_DENOMINATOR()const{return 60;}Route getRouteInfo(int)const{return Route();}} GC;
struct Player {int getBestRoute()const{++routeReads;return bestRoute;}} player;
#define GET_PLAYER(i) player
int stepDistance(int ax,int ay,int bx,int by){return std::max(abs(ax-bx),abs(ay-by));}
extern bool lookupFromOtherTU(const void*,int&);
'''
body=r'''
unsigned int seed=813;
int random(int n){seed=1664525U*seed+1013904223U;return (seed>>1)%n;}
int main(){
    int keyA=1,keyB=2,value;
    assert(!PathHeuristicContext::lookup(&keyA,value));
    {
        PathHeuristicContext a(&keyA);assert(!PathHeuristicContext::lookup(&keyA,value));
        PathHeuristicContext::remember(&keyA,0);assert(lookupFromOtherTU(&keyA,value)&&value==0);
        {PathHeuristicContext b(&keyB);assert(!PathHeuristicContext::lookup(&keyA,value));PathHeuristicContext::remember(&keyB,71);assert(lookupFromOtherTU(&keyB,value)&&value==71);}
        assert(PathHeuristicContext::lookup(&keyA,value)&&value==0);
        {PathHeuristicContext disabled(&keyA,false);PathHeuristicContext::remember(&keyA,99);assert(!lookupFromOtherTU(&keyA,value));}
        assert(PathHeuristicContext::lookup(&keyA,value)&&value==0);
    }
    assert(!lookupFromOtherTU(&keyA,value));
    {
        int h=0,l=0;bool enabled=false;
        PathHeuristicContext a(&keyA,true,true);
        PathHeuristicContext::rememberHeuristic(&keyA,1,200,300);
        assert(PathHeuristicContext::lookupHeuristic(&keyA,1,h,l,enabled)&&enabled&&h==200&&l==300);
        // Same slot, different full distance must be a miss, not a false hit.
        PathHeuristicContext::rememberHeuristic(&keyA,17,400,500);
        assert(!PathHeuristicContext::lookupHeuristic(&keyA,1,h,l,enabled)&&enabled);
        assert(PathHeuristicContext::lookupHeuristic(&keyA,17,h,l,enabled)&&h==400&&l==500);
        assert(!PathHeuristicContext::lookupHeuristic(&keyA,-1,h,l,enabled)&&!enabled);
        {PathHeuristicContext b(&keyB,true,true);assert(!PathHeuristicContext::lookupHeuristic(&keyA,17,h,l,enabled)&&!enabled);}
        assert(PathHeuristicContext::lookupHeuristic(&keyA,17,h,l,enabled)&&h==400&&l==500);
        {PathHeuristicContext disabled(&keyA,false,true);PathHeuristicContext::rememberHeuristic(&keyA,17,9,9);assert(!PathHeuristicContext::lookupHeuristic(&keyA,17,h,l,enabled)&&!enabled);}
        assert(PathHeuristicContext::lookupHeuristic(&keyA,17,h,l,enabled)&&h==400&&l==500);
    }
    CvUnit units[512];int checks=0;
    unsigned __int64 before=0,after=0;
    unsigned __int64 routeBefore=0,routeAfter=0;
    for(int trial=0;trial<12000;++trial){
        CvSelectionGroup group;group.domain=trial%3;
        const int size=1+random(trial%4==0?512:12);
        for(int i=0;i<size;++i){units[i].movement=1+random(1800);group.members.push_back(&units[i]);}
        bestRoute=trial%7==0?NO_ROUTE:0;routeCost=1+random(60);
        // Each new query sees any movement changes; no cross-query reuse.
        for(int query=0;query<2;++query){
            if(query){units[0].movement=trial%23==0?0:1;bestRoute=trial%11==0?NO_ROUTE:0;}
            PathHeuristicContext context(&group,true,query!=0 && group.domain==DOMAIN_LAND);
            int previousX=0,previousY=0;
            for(int target=0;target<24;++target){
                int dx=random(300),dy=random(300),a=0,b=0;
                if(target%3){dx=previousX;dy=previousY;}else{previousX=dx;previousY=dy;}
                unitReads=routeReads=0;int x=oldHeuristic(&group,0,0,dx,dy,a);before+=unitReads;routeBefore+=routeReads;
                unitReads=routeReads=0;int y=newHeuristic(&group,0,0,dx,dy,b);after+=unitReads;routeAfter+=routeReads;
                assert(x==y && a==b);++checks;
            }
        }
        units[0].movement=1; // reused pointer, new context must recompute
        {PathHeuristicContext context(&group);int a=0,b=0;assert(oldHeuristic(&group,0,0,8,8,a)==newHeuristic(&group,0,0,8,8,b));assert(a==b);}
        {PathHeuristicContext disabled(&group,false);int a=0,b=0;assert(oldHeuristic(&group,0,0,9,9,a)==newHeuristic(&group,0,0,9,9,b));assert(a==b);}
    }
    assert(after<before/5);
    assert(routeAfter*4<routeBefore*3);
    printf("PASS: %d actual old/new heuristic comparisons, nested/disabled/fresh contexts and cross-TU identity; unit reads %I64u -> %I64u\n",checks,before,after);
    printf("PASS: exact distance keys/collisions, memo on/off, changed route/zero movement; route queries %I64u -> %I64u; context %d bytes\n",routeBefore,routeAfter,(int)sizeof(PathHeuristicContext));
}
'''
(out/'heuristic.cpp').write_text(prefix+old+'\n'+new+'\n'+body)
(out/'other.cpp').write_text('#include "PathHeuristicCache.h"\nbool lookupFromOtherTU(const void* group,int& value){return PathHeuristicContext::lookup(group,value);}\n')
sdk=ROOT/'Build/deps/Microsoft Visual C++ Toolkit 2003';sdk=sdk if sdk.exists() else ROOT.parents[1]/'Build/deps/Microsoft Visual C++ Toolkit 2003';env=dict(os.environ);env['PATH']=str(sdk/'bin')+os.pathsep+env['PATH']
subprocess.run([str(sdk/'bin/cl.exe'),'/nologo','/O2','/MD','/EHsc','/I'+str(sdk/'include'),'/I'+str(ROOT/'Sources'),'/Feheuristic.exe','heuristic.cpp','other.cpp','/link','/LIBPATH:'+str(sdk/'lib')],cwd=out,env=env,check=True)
subprocess.run([str(out/'heuristic.exe')],cwd=out,env=env,check=True)
