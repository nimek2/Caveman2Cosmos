"""VC71 fixture for the actual route-eligibility function before/after pruning."""
from pathlib import Path
import os
import subprocess

repo = Path(__file__).resolve().parents[1]
out = repo / 'Build/RouteBuildEligibilityRegression'
out.mkdir(parents=True, exist_ok=True)
current = (repo / 'Sources/CvPlayer.cpp').read_bytes().decode('latin1')
previous = subprocess.check_output(['git', 'show', '8135a4b7d:Sources/CvPlayer.cpp'], cwd=repo).decode('latin1')


def extract(text, name):
    start = text.index('bool CvPlayer::isRouteValid(')
    end = text.index('\n// bConnect', start)
    return text[start:end].replace('CvPlayer::isRouteValid(', 'CvPlayer::' + name + '(')


fixture = r'''
#include <cassert>
#include <cstdio>
#include <cstddef>
typedef int RouteTypes; typedef int BuildTypes; typedef int TechTypes;
const int NO_TECH=-1;
int tech=0,obsolete=-1,hasAction=0,automated=0,playerAllowed=0,domainAllowed=0,checks=0;
struct Build { bool isDisabled()const{return false;} int getTechPrereq()const{return 0;} int getObsoleteTech()const{return obsolete;} };
struct Globals { Build getBuildInfo(int)const{return Build();} } GC;
struct Team { bool isHasTech(int t)const{return t==0?tech!=0:tech==2;} } team;
#define GET_TEAM(x) team
struct CvPlot { int route; int getRouteType()const{return route;} int getRouteTypeForBuild(int)const{return route;} };
struct CvUnit { bool hasBuild(int)const{return hasAction!=0;} bool canBuild(const CvPlot*,int)const{
 if(!hasAction || automated)return false; ++checks; return playerAllowed && domainAllowed; } };
struct CvPlayer { int getTeam()const{return 0;} bool canBuild(const CvPlot*,int)const{++checks;return playerAllowed!=0;}
 bool before(int,int,const CvPlot*,const CvUnit*)const; bool after(int,int,const CvPlot*,const CvUnit*)const; };
'''
fixture += extract(previous, 'before') + extract(current, 'after')
fixture += r'''
int main(){
 CvPlayer p;CvUnit u;CvPlot plot;int cases=0,saved=0;
 for(tech=0;tech<3;++tech)for(obsolete=-1;obsolete<2;++obsolete)
 for(hasAction=0;hasAction<2;++hasAction)for(automated=0;automated<2;++automated)
 for(playerAllowed=0;playerAllowed<2;++playerAllowed)for(domainAllowed=0;domainAllowed<2;++domainAllowed)
 for(int route=0;route<2;++route)for(int hasPlot=0;hasPlot<2;++hasPlot)for(int hasBuilder=0;hasBuilder<2;++hasBuilder){
  plot.route=route; const CvPlot* q=hasPlot?&plot:NULL;const CvUnit* b=hasBuilder?&u:NULL;
  checks=0;bool before=p.before(0,0,q,b);int oldChecks=checks;
  checks=0;bool after=p.after(0,0,q,b);assert(before==after);assert(checks<=oldChecks);
  saved+=oldChecks-checks;++cases;
 }
 assert(saved>0);printf("PASS: %d eligibility cases; %d redundant player checks removed\n",cases,saved);
}
'''
(out / 'test.cpp').write_text(fixture)
sdk=next(p/'Build/deps/Microsoft Visual C++ Toolkit 2003' for p in (repo,*repo.parents) if (p/'Build/deps/Microsoft Visual C++ Toolkit 2003/bin/cl.exe').exists())
env = dict(os.environ)
env['PATH'] = str(sdk / 'bin') + os.pathsep + env['PATH']
subprocess.run([str(sdk / 'bin/cl.exe'), '/nologo', '/O2', '/EHsc', '/MD',
                '/I'+str(sdk / 'include'), '/Fetest.exe', '/Fotest.obj', 'test.cpp',
                '/link', '/LIBPATH:'+str(sdk / 'lib')], cwd=out, env=env, check=True)
subprocess.run([str(out / 'test.exe')], cwd=out, env=env, check=True)
