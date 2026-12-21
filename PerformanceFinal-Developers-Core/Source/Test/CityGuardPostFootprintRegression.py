"""Actual guard-position selection must produce a post its city can recognize.

Exercise expanded cities, detached work plots, clipped and wrapped maps. The
movement/safety oracle is controlled; the selector and path-limit helper are
the actual C++ functions, compiled with the production VC71 runtime.
"""
import re, subprocess
from NativeRegression import ROOT, function, compile_and_run
from GuardTestNormalization import normalize_guard_followups

BASE = '27cdb8b3a' # This branch's exact pre-fix guard implementation.
before = subprocess.check_output(['git','show',BASE+':Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
after = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')

def block(text):
    body=function(text,'bool CvUnitAI::AI_guardCity(')
    start=body.index('if (!bGuardInCity)\n');a=body.index('{',start);b=a+1;depth=1
    while depth:depth+=(body[b]=='{')-(body[b]=='}');b+=1
    return body[a:b]

# Only the post candidate footprint and its reserve change. Keep the existing
# minimum-garrison, danger, happiness, ejection and mission rules unchanged.
stable='\t\t\t\t\t// Do not reconsider every city tile for an already useful outpost.\n\t\t\t\t\tif (!bGuardInCity && AI_keepCityGuardPost(pCity)) return true;\n\n'
def without_optional_probes(body):
    # routeRev's historical oracle also contains disabled diagnostic macros.
    import re
    body=re.sub(r'^\s*PATH_OPP_(?:DEFENDER_REASON|DEFENSE|ELEMENT|DEFENDER_OUTCOME)\([^\n]*\);\n','',body,flags=re.M)
    body=body.replace('PATH_OPP_DEFENDER_CHECK(TOO_FAR,iPathTurns <= iMaxPath)','iPathTurns <= iMaxPath')
    body=body.replace('PATH_OPP_DEFENDER_CHECK(SCORE_TOO_LOW,iPathTurns < iBestValue)','iPathTurns < iBestValue')
    return body

assert without_optional_probes(function(before,'bool CvUnitAI::AI_guardCity(').replace(block(before),'POSTS')) == without_optional_probes(function(normalize_guard_followups(after,before),'bool CvUnitAI::AI_guardCity(').replace(block(after),'POSTS').replace(stable,'',1))
globals_text=(ROOT/'Sources/CvGlobals.cpp').read_text(encoding='latin1')
arrays=[]
for name in ('aiCityPlotX','aiCityPlotY'):
    body=re.search(r'int '+name+r'\[NUM_CITY_PLOTS\]\s*=\s*\{([^}]+)\}',globals_text).group(1)
    values=[int(x) for x in re.findall(r'-?\d+',body)]
    assert len(values)==37
    arrays.append(','.join(map(str,values)))
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#define MAX_INT INT_MAX
#define NUM_CITY_PLOTS_2 21
#define PROFILE(x)
#define MISSIONAI_GUARD_CITY 5
#define PATH_OPP_DEFENDER_CHECK(tag,expr) (expr)
#define FAssert(x) assert(x)
const int xs[37]={XS},ys[37]={YS};
int width=108,height=200;bool wrapX=true,wrapY=false;
struct Group{};
struct CvPlot {
 int id,x,y,owner,region,enemy,defense,danger,damage,feature,reservations,turns;
 bool exists,valid,reachable,unsafe;
 int area()const{return region;}int getOwner()const{return owner;}int getNumVisibleEnemyUnits(int)const{return enemy;}
 int defenseModifier(int,bool)const{return defense;}int getDangerCount(int)const{return danger;}
 int getTotalTurnDamage(Group*)const{return damage;}int getFeatureTurnDamage()const{return feature;}
};
std::vector<CvPlot> all;
struct CvCity {
 int getNumCityPlots()const{return all.size();}
 std::vector<CvPlot*> plots(int count)const{std::vector<CvPlot*> r;for(int i=0;i<count&&i<(int)all.size();++i)if(all[i].exists)r.push_back(&all[i]);return r;}
 std::vector<CvPlot*> plots()const{return plots(getNumCityPlots());}
};
struct Player{int AI_plotTargetMissionAIs(CvPlot* p,int,Group*,int){return p->reservations;}}player;
#define GET_PLAYER(x) player
struct PlotDangerCacheScope{PlotDangerCacheScope(int){}};
struct CvUnitAI {
 Group group;CvPlot* end;CvPlot* origin;int paths;
 bool AI_plotValid(CvPlot* p){return p->valid;}
 int getOwner(){return 0;}int getTeam(){return 0;}int area(){return 0;}
 Group* getGroup(){return &group;}bool atPlot(CvPlot* p){return p==origin;}
 bool generatePath(CvPlot* p,int,bool,int* turns,int limit){++paths;*turns=p->turns;end=p;return p->reachable&&p->turns<=limit;}
 CvPlot* getPathEndTurnPlot(){return end;}
 bool exposedToDanger(CvPlot* p,int,bool){return p->unsafe;}
 int old(CvCity*,CvPlot*);int fixed(CvCity*,CvPlot*);
};
int norm(int x,int n,bool wrap){return wrap?(x%n+n)%n:x;}
bool recognizes(const CvPlot& post){
 for(int i=0;i<21;++i)if(norm(post.x+xs[i],width,wrapX)==all[0].x&&norm(post.y+ys[i],height,wrapY)==all[0].y)return true;
 return false;
}
unsigned rng=9137;int rnd(int n){rng=1664525*rng+1013904223;return (rng>>8)%n;}
void world(int count,int x,int y){
 all.assign(count,CvPlot());
 for(int i=0;i<count;++i){CvPlot& p=all[i];p.id=i;
  int dx=i<37?xs[i]:8+i-37,dy=i<37?ys[i]:8;
  p.x=norm(x+dx,width,wrapX);p.y=norm(y+dy,height,wrapY);
  p.exists=p.x>=0&&p.x<width&&p.y>=0&&p.y<height;
  p.valid=p.reachable=true;p.turns=1;
 }
}
int oracle(){int best=-1,score=0;
 for(int i=0;i<std::min(21,(int)all.size());++i){const CvPlot& p=all[i];
  if(!p.exists||!p.valid||p.region!=0||p.owner!=0||p.enemy)continue;
  int value=p.defense*(100+p.danger)/100;if(p.damage||p.feature)value=0;
  if(i==0)value=(value+2)/2;else if(p.reservations>0)value/=p.reservations+1;
  if(value<=0||!p.reachable||p.unsafe)continue;
  int v=value*1000/(p.turns+2);if(v>score){score=v;best=i;}
 }
 return best;
}
'''.replace('XS',arrays[0]).replace('YS',arrays[1])
fixture+=function((ROOT/'Sources/DefenderPathLimit.h').read_text(),'inline int defenderPositionPathLimit(')+'\n'
start=after.index('struct CityGuardPositionCandidate');end=after.index('\n\t};',start)+len('\n\t};')
fixture+=after[start:end]+'\n'
for text,name in ((before,'old'),(after,'fixed')):
    b=block(text)
    # Evaluate the actual city range once, just as Boost foreach does.
    b,n=re.subn(r'foreach_\(CvPlot \* pLoopPlot, (pCity->plots\([^\n]*\))\)',
        r'std::vector<CvPlot*> view=\1;for(size_t pi=0;pi<view.size();++pi)if(CvPlot* pLoopPlot=view[pi])',b)
    assert n==1
    fixture+='int CvUnitAI::'+name+'(CvCity* pCity,CvPlot* pPlot){CvPlot* pBestPlot=NULL;CvPlot* pBestGuardPlot=NULL;'+b+'return pBestGuardPlot?pBestGuardPlot->id:-1;}\n'
fixture+=r'''
int main(){CvCity city;CvUnitAI u;u.paths=0;
 // Exact Delhi geometry from the trace: city95,49, post98,48.
 world(37,95,49);u.origin=&all[0];all[3].defense=20;
 int remote=-1;for(int i=0;i<37;++i)if(xs[i]==3&&ys[i]==-1)remote=i;
 assert(remote>=21);all[remote].defense=300;
 assert(u.old(&city,&all[0])==remote);assert(!recognizes(all[remote]));
 assert(u.fixed(&city,&all[0])==3);assert(recognizes(all[3]));
 // Detached settlement work plots must not become unrelated city posts.
 world(42,95,49);u.origin=&all[0];all[3].defense=20;all[41].defense=1000;
 assert(u.old(&city,&all[0])==41);assert(u.fixed(&city,&all[0])==3);
 int changed=0,localUnchanged=0,clipped=0,wrapped=0;long oldPaths=0,newPaths=0;
 for(int trial=0;trial<60000;++trial){
  width=trial%3==0?8:108;height=trial%5==0?7:200;wrapX=(trial%2)!=0;wrapY=(trial%4)==0;
  int count=trial%4==0?9:(trial%4==1?21:37+rnd(12));
  int x=rnd(width),y=rnd(height);world(count,x,y);u.origin=&all[0];
  for(int i=0;i<count;++i){CvPlot& p=all[i];p.owner=rnd(8)==0;p.region=rnd(8)==0;p.enemy=rnd(12)==0;
   p.defense=rnd(301);p.danger=rnd(100);p.damage=rnd(20)==0;p.feature=rnd(20)==0;
   p.reservations=rnd(5);p.turns=rnd(15);p.valid=rnd(9)!=0;p.reachable=rnd(7)!=0;p.unsafe=rnd(8)==0;
   clipped+=!p.exists;
  }
  u.paths=0;int old=u.old(&city,&all[0]);oldPaths+=u.paths;u.paths=0;int now=u.fixed(&city,&all[0]);newPaths+=u.paths;
  assert(now==oracle());if(now>=0)assert(recognizes(all[now]));
  if(old>=0&&old<21){assert(now==old);++localUnchanged;}
  if(old!=now)++changed;if(wrapX||wrapY)++wrapped;
 }
 assert(changed>0&&localUnchanged>0&&clipped>0&&wrapped>0&&newPaths<=oldPaths);
 printf("PASS: Delhi and detached-post reproductions + 60000 actual selectors; %d corrected remote choices, %d local choices preserved, paths %ld -> %ld; wrapped/clipped maps and independent local oracle\n",changed,localUnchanged,oldPaths,newPaths);
}
'''
compile_and_run(fixture,'CityGuardPostFootprintRegression')
