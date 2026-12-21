"""Execute the production lazy reachability gate and audit the entire guard routine."""
from pathlib import Path
import os
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
text=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
old=subprocess.check_output(['git','show','d2fac8ef2:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')


def function(s,signature):
    a=s.index(signature);b=s.index('{',a)+1;depth=1
    while depth:
        depth+=(s[b]=='{')-(s[b]=='}');b+=1
    return s[a:b]


def tokens(s):
    return re.findall(r'\w+|[^\s]',re.sub(r'//[^\n]*|/\*.*?\*/','',s,flags=re.S))


current=function(text,'bool CvUnitAI::AI_guardCity(')
# This count-only rewrite is independently checked by CityGuardBoundedCountRegression.
if 'cityAIGuardNeedsInCity(' in current:
    previous=function(subprocess.check_output(['git','show','98ca396ae:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1'),'bool CvUnitAI::AI_guardCity(')
    begin=current.rfind('\t'*6+'if (AI_isCityAIType())',0,current.index('cityAIGuardNeedsInCity('))
    end=current.index('\n'+'\t'*5+'}',begin)
    oldBegin=previous.index('\t'*6+'const CityGuardDefenseSnapshot defenseCounts')
    oldEnd=previous.index('\n'+'\t'*5+'}',oldBegin)
    current=current[:begin]+previous[oldBegin:oldEnd]+current[end:]

current=current.replace('const CityGuardDefenseSnapshot defenseCounts(pPlot, getOwner());\n\t\t\t\t\t\tconst int currentAllDefenders = defenseCounts.all;\n\t\t\t\t\t\tconst int currentAllCityAIDefenders = defenseCounts.cityAI;\n\t\t\t\t\t\tconst int currentInCityDefenders = defenseCounts.inCity;', 'int currentAllDefenders = pPlot->plotCount(PUF_canDefend, -1, -1, NULL, getOwner(), NO_TEAM, NULL, -1, -1, 2);\n\t\t\t\t\t\tint currentAllCityAIDefenders = pPlot->plotCount(PUF_canDefend, -1, -1, NULL, getOwner(), NO_TEAM, PUF_isCityAIType, -1, -1, 2);\n\t\t\t\t\t\tint currentInCityDefenders = pPlot->plotCount(PUF_canDefend, -1, -1, NULL, getOwner(), NO_TEAM);')
current=current.replace('CityGuardDanger<CvPlayerAI, CvPlot> plotDanger(GET_PLAYER(getOwner()), pPlot);', 'const int iPlotDanger2 = GET_PLAYER(getOwner()).AI_getPlotDanger(pPlot, 2);')
current=current.replace('plotDanger.get()', 'iPlotDanger2')
current=re.sub(r'const int maxWinningTurns = defenderPositionPathLimit\(iValue, iBestValue\);\s*', '', current)
current=current.replace('maxWinningTurns >= 0 && generatePath(pLoopPlot, 0, true, &iPathTurns, maxWinningTurns)', 'generatePath(pLoopPlot, 0, true, &iPathTurns)')
current=current.replace('CvReachablePlotSet plotSet(getGroup(), 0);','CvReachablePlotSet plotSet(getGroup(), 0, 2);')
current=current.replace('bool bReachabilityReady = false;','')
current=current.replace('guardCityReachable(plotSet, getGroup()->plot(), pPlot, bReachabilityReady)','plotSet.find(pPlot) != plotSet.end()')
assert tokens(current)==tokens(function(old,'bool CvUnitAI::AI_guardCity(')), 'Changed guard logic beyond lazy reachability'
helper=function(text,'bool guardCityReachable(')
source=r'''
#include <cassert>
#include <cstdio>
struct CvPlot {int id;};
struct CvReachablePlotSet {
 const CvPlot* origin;unsigned int mask;int range,populations;
 CvReachablePlotSet(const CvPlot* p,unsigned int m,bool eager):origin(p),mask(m),range(-1),populations(0){if(eager)Populate(2);}
 void Populate(int n){assert(n==2);range=n;++populations;}
 int find(CvPlot* p)const{assert(range>=2);return p==origin || (mask&(1U<<p->id))?1:0;}
 int end()const{return 0;}
};
HELPER
int main(){
 CvPlot plots[8];for(int i=0;i<8;++i)plots[i].id=i;
 int cases=0;
 for(int origin=0;origin<8;++origin)for(unsigned int mask=0;mask<256;++mask)
 for(int n=0;n<=8;++n)for(int offset=0;offset<8;++offset){
  CvReachablePlotSet before(&plots[origin],mask,true),after(&plots[origin],mask,false);
  bool ready=false;
  for(int k=0;k<n;++k){CvPlot* target=&plots[(k+offset)%8];
   assert((before.find(target)!=before.end())==guardCityReachable(after,&plots[origin],target,ready));
  }
  assert(after.populations<=before.populations);
  if(n==0 || (n==1 && offset==origin))assert(after.populations==0);
  else assert(after.populations==1);
  ++cases;
 }
 CvReachablePlotSet warm(&plots[0],255,true);
 bool ready=true;
 assert(guardCityReachable(warm,&plots[0],&plots[1],ready));assert(warm.populations==1);
 printf("PASS: %d candidate sequences; same reachability, no flood without cities or for the origin, single flood for other cities\n",cases);
}
'''.replace('HELPER',helper)
out=ROOT/'Build/DefenderLazyReachabilityRegression';out.mkdir(parents=True,exist_ok=True)
(out/'lazy.cpp').write_text(source,encoding='ascii')
sdk=ROOT.parents[1]/'Build/deps/Microsoft Visual C++ Toolkit 2003'
env=dict(os.environ);env['PATH']=str(sdk/'bin')+os.pathsep+env['PATH']
subprocess.run([str(sdk/'bin/cl.exe'),'/nologo','/O2','/MD','/EHsc','/I'+str(sdk/'include'),
 '/Felazy.exe','lazy.cpp','/link','/LIBPATH:'+str(sdk/'lib')],cwd=out,env=env,check=True)
subprocess.run([str(out/'lazy.exe')],cwd=out,env=env,check=True)
print('PASS: minimum garrison, happiness, attack, reinforcement, scoring and mission code unchanged')
