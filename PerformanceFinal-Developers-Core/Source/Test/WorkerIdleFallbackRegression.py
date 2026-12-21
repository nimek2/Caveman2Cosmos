"""Execute the real worker city fallback in a repeated AI-update harness."""
import re,subprocess
from PerformancePortTestSupport import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','27636504c:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
def block(source):
    f=function(source,'bool CvUnitAI::AI_nextCityToImprove(')
    b=function(f,'if (atPlot(pBestCity->plot()))')
    logging=function(b,'if (gUnitLogLevel > 2)')
    b=b.replace(logging,'')
    return re.sub(r'CvWString \w+;','',b)
fixture=r'''
#include <cassert>
#include <cstdio>
enum {MISSION_SKIP=1,MISSIONAI_REGROUP=2};
struct CvPlot{};struct CvCity{CvPlot tile;const CvPlot* plot()const{return &tile;}};
struct Group {bool held,allow;int pushes;const CvPlot* target;
 bool pushMissionInternal(int mission,int,int,int,bool,bool,int ai,const CvPlot* p){assert(mission==MISSION_SKIP&&ai==MISSIONAI_REGROUP);++pushes;target=p;if(allow)held=true;return allow;}};
struct CvUnitAI {Group group;bool present;bool atPlot(const CvPlot*)const{return present;}Group* getGroup(){return &group;}
 bool before(const CvCity* pBestCity){OLD return false;}
 bool after(const CvCity* pBestCity){NEW return false;}
};
int main(){CvCity city;int oldDecisions=0,newDecisions=0;
 for(int attempt=0;attempt<1000;++attempt){
  CvUnitAI unit;unit.present=true;unit.group.held=false;unit.group.allow=true;unit.group.pushes=0;
  for(int i=0;i<50&&!unit.group.held;++i){++oldDecisions;if(!unit.before(&city))break;}
  assert(!unit.group.held&&unit.group.pushes==0);
  for(int i=0;i<50&&!unit.group.held;++i){++newDecisions;if(!unit.after(&city))break;}
  assert(unit.group.held&&unit.group.pushes==1&&unit.group.target==city.plot());
 }
 CvUnitAI rejected;rejected.present=true;rejected.group.allow=false;rejected.group.pushes=0;rejected.group.held=false;
 assert(!rejected.after(&city)&&!rejected.group.held&&rejected.group.pushes==1);
 CvUnitAI remote;remote.present=false;remote.group.pushes=0;assert(!remote.after(&city)&&remote.group.pushes==0);
 printf("PASS actual fallback branch: 1000 idle workers, repeated decisions %d -> %d; failed mission does not claim success; remote workers unchanged\n",oldDecisions,newDecisions);
}
'''.replace('OLD',block(old)).replace('NEW',block(new))
if __name__=='__main__':
    current=function(new,'bool CvUnitAI::AI_nextCityToImprove(')
    current=current.replace('// Claim success only after actually ending the idle worker decision.\n\t\t\treturn getGroup()->pushMissionInternal(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_REGROUP, pBestCity->plot());','return true;')
    assert 'else if (isHuman())' in current
    assert 'if (isHuman() && pBestCity != NULL)' in current
    compile_and_run(fixture,'worker_idle_fallback')
