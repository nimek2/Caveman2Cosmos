"""Execute actual reachability expansion before/after terminal short-circuit."""
from pathlib import Path
import os,subprocess
R=Path(__file__).resolve().parents[1]
def function(s,sig):
 a=s.index(sig);b=s.index('{',a)+1;d=1
 while d:d+=(s[b]=='{')-(s[b]=='}');b+=1
 return s[a:b]
sig='void CvReachablePlotSet::enumerateReachablePlotsInternal('
old=function(subprocess.check_output(['git','show','ff501126f:Sources/CvReachablePlotSet.cpp'],cwd=R).decode('latin1'),sig).replace('enumerateReachablePlotsInternal','reference')
new=function((R/'Sources/CvReachablePlotSet.cpp').read_text(encoding='latin1'),sig)
pre=r'''
#include <cassert>
#include <cstdio>
#include <cstring>
#include <map>
#include <vector>
#include <utility>
#include <boost155/foreach.hpp>
#define foreach_(d,r) BOOST_155_FOREACH(d,r)
#define PROFILE_EXTRA_FUNC()
namespace stdext{template<class K,class V>class hash_map:public std::map<K,V>{};}
struct CvPlot{int id,team;bool revealed;std::vector<CvPlot*> neighbours;int getX()const{return id;}int getY()const{return 0;}int getTeam()const{return team;}bool isRevealed(int,bool)const{return revealed;}const std::vector<CvPlot*>& adjacent()const{return neighbours;}}plots[25];
struct Group{int getTeam()const{return 1;}}group;
bool valid[25][25],hint[25][25],dest[25];int destCalls;
bool ContextFreeNewPathValidFunc(const Group*,int from,int,int to,int,int,bool,bool,int,void*,bool* h){*h=hint[from][to];return valid[from][to];}
bool NewPathDestValid(const Group*,int to,int,int,bool& war){++destCalls;war=false;return dest[to];}
struct CvReachablePlotInfo{int iStepDistance,iOutsideOwnedDistance,iOpaqueInfo[3];bool operator==(const CvReachablePlotInfo& b)const{return memcmp(this,&b,sizeof(*this))==0;}};
struct CvReachablePlotSet{
 stdext::hash_map<CvPlot*,CvReachablePlotInfo>* m_reachablePlots;CvReachablePlotSet* m_proxyTo;const Group* m_group;int m_iFlags,m_iOutsideOwnedRange;
 CvReachablePlotSet():m_proxyTo(0),m_group(&group),m_iFlags(0),m_iOutsideOwnedRange(-1){m_reachablePlots=new stdext::hash_map<CvPlot*,CvReachablePlotInfo>();}
 ~CvReachablePlotSet(){delete m_reachablePlots;}
 void enumerateReachablePlotsInternal(int,int,std::vector<std::pair<CvPlot*,int> >&);
 void reference(int,int,std::vector<std::pair<CvPlot*,int> >&);
};
unsigned int seed=9;unsigned int rnd(){seed=1664525*seed+1013904223;return seed;}
bool bit(){return (rnd()>>16)&1;}
'''
post=r'''
int main(){int skipped=0,beforeTotal=0;
 for(int n=0;n<12000;++n){
  for(int k=0;k<25;++k){plots[k].id=k;plots[k].team=bit()?1:2;plots[k].revealed=bit();dest[k]=bit();plots[k].neighbours.clear();
   for(int j=0;j<25;++j){valid[k][j]=bit();hint[k][j]=bit();if(j!=k && (rnd()>>16)%5==0)plots[k].neighbours.push_back(&plots[j]);}
  }
  int origin=(rnd()>>16)%25,range=1+(rnd()>>16)%5;
  CvReachablePlotSet before,after;before.m_iOutsideOwnedRange=after.m_iOutsideOwnedRange=(rnd()>>16)%4-1;
  CvReachablePlotInfo info;memset(&info,0,sizeof(info));(*before.m_reachablePlots)[&plots[origin]]=info;(*after.m_reachablePlots)[&plots[origin]]=info;
  std::vector<std::pair<CvPlot*,int> > a,b;a.push_back(std::make_pair(&plots[origin],0));b=a;
  destCalls=0;before.reference(range,1,a);int oldCalls=destCalls;beforeTotal+=oldCalls;destCalls=0;after.enumerateReachablePlotsInternal(range,1,b);
  assert(*before.m_reachablePlots==*after.m_reachablePlots);assert(destCalls<=oldCalls);skipped+=oldCalls-destCalls;
 }
 assert(skipped>10000);printf("PASS: 12000 actual expansion comparisons, identical membership/distances/border limits/reveal handling; avoided %d of %d fallback checks\n",skipped,beforeTotal);
}
'''
out=R/'Build/ReachabilityTerminalRegression';out.mkdir(parents=True,exist_ok=True);(out/'check.cpp').write_text(pre+'\n'+old+'\n'+new+'\n'+post,encoding='ascii')
sdk=R.parents[1]/'Build/deps/Microsoft Visual C++ Toolkit 2003';env=dict(os.environ);env['PATH']=str(sdk/'bin')+os.pathsep+env['PATH']
subprocess.run([str(sdk/'bin/cl.exe'),'/nologo','/O2','/MD','/EHsc','/I'+str(sdk/'include'),'/I'+str(R.parents[1]/'Build/deps/Boost-1.55.0/include'),'/Fecheck.exe','check.cpp','/link','/LIBPATH:'+str(sdk/'lib')],cwd=out,env=env,check=True)
subprocess.run([str(out/'check.exe')],cwd=out,env=env,check=True)
