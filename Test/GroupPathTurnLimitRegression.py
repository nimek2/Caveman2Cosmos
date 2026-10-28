"""Execute actual AI_group candidate path/score blocks: enforce the caller's existing limit."""
from NativeRegression import ROOT,function,compile_and_run
import subprocess
old=subprocess.check_output(['git','show','HEAD:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1');new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
a=function(old,'bool CvUnitAI::AI_group(');b=function(new,'bool CvUnitAI::AI_group(')
assert a.replace('&iPathTurns))','&iPathTurns, params.iMaxPath))',1)==b
start='if (generatePath(unit->plot(),';block=lambda s:function(s,start)
code=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#include <climits>
enum{MAX_INT=INT_MAX,MOVE_OUR_TERRITORY=1};
struct Params{int iMaxPath;};struct Group{int n,cargo;int getCargo()const{return cargo;}int getNumUnits()const{return n;}};
struct Plot{int turns;bool reachable;};struct Unit{Group g;Plot p;Group* getGroup(){return &g;}Plot* plot(){return &p;}};
struct Selector{int queries,lastLimit;bool bounded;bool generatePath(const Plot* p,int,bool,int* turns,int limit=MAX_INT){++queries;lastLimit=limit;*turns=p->turns;return p->reachable&&(limit<0||p->turns<=limit);}
 Unit* before(std::vector<Unit>& units,const Params& params,bool bCanDefend){int iBestValue=MAX_INT;Unit*pBestUnit=NULL;for(size_t i=0;i<units.size();++i){Unit*unit=&units[i];Group*group=unit->getGroup();int iPathTurns;OLD}return pBestUnit;}
 Unit* after(std::vector<Unit>& units,const Params& params,bool bCanDefend){int iBestValue=MAX_INT;Unit*pBestUnit=NULL;for(size_t i=0;i<units.size();++i){Unit*unit=&units[i];Group*group=unit->getGroup();int iPathTurns;NEW}return pBestUnit;}};
unsigned seed=923;int rnd(int n){seed=seed*1664525+1013904223;return(seed>>1)%n;}
int main(){Selector x,y;for(int trial=0;trial<50000;++trial){std::vector<Unit> u(1+rnd(60));for(size_t i=0;i<u.size();++i){u[i].g.n=1+rnd(180);u[i].g.cargo=rnd(20);u[i].p.turns=rnd(150);u[i].p.reachable=rnd(4)!=0;}
 Params p;p.iMaxPath=trial%13==0?MAX_INT:rnd(13)-1;x.queries=y.queries=0;bool defend=rnd(2)!=0;assert(x.before(u,p,defend)==y.after(u,p,defend));assert(x.queries==y.queries&&y.lastLimit==p.iMaxPath);
 }puts("PASS 50000 actual grouping path/score selections: exact goals/ties, existing zero/finite/unbounded turn caps, failed paths; every path query receives its caller limit; no admission/contract predicate moved");}
'''.replace('OLD',block(a)).replace('NEW',block(b))
compile_and_run(code,'group_path_turn_limit')
