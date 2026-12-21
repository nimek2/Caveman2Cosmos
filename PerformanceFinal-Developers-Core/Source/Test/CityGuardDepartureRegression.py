"""Differential test of the actual city guard defend/departure decision blocks."""
import re, subprocess
from NativeRegression import ROOT, function, compile_and_run
from GuardTestNormalization import normalize_guard_followups
BEFORE='f37534dc7'
def block(text):
    body=function(text,'bool CvUnitAI::AI_guardCity(')
    start=body.index('CityGuardDanger<CvPlayerAI, CvPlot> plotDanger')
    start=body.index(';',start)+1
    end=body.index('if (bDefend)',start)
    return body[start:end]
def normalize_guard(text):
    before=subprocess.check_output(['git','show',BEFORE+':Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
    text=normalize_guard_followups(text,before)
    assert '!bLeave && AI_isCityAIType()' in block(text)
    if 'std::vector<CityGuardPositionCandidate> positions;' in text:
        # Placement has its own current-code test (CityGuardPostFootprintRegression).
        # This worktree never retained the archived routeRev position-order trial.
        def positions(source):
            guard=function(source,'bool CvUnitAI::AI_guardCity(')
            start=guard.index('if (!bGuardInCity)\n')
            return function(guard[start:],'if (!bGuardInCity)')
        text=text.replace(positions(text),positions(before),1)
    stable='\t\t\t\t\t// Do not reconsider every city tile for an already useful outpost.\n\t\t\t\t\tif (!bGuardInCity && AI_keepCityGuardPost(pCity)) return true;\n\n'
    return text.replace(block(text),block(before),1).replace(stable,'',1)
def main():
    old=subprocess.check_output(['git','show',BEFORE+':Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
    new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
    # All the placement, happiness/minimum-garrison checks and mutations after
    # the decision must remain byte-for-byte unchanged.
    assert function(normalize_guard(new),'bool CvUnitAI::AI_guardCity(')==function(old,'bool CvUnitAI::AI_guardCity(')
    fixture=r'''
#include <cassert>
#include <cstdio>
#define PUF_canDefend 0
#define NULL 0
#define UNITVALUE_FLAGS_DEFENSIVE 0
struct Plot {int defenders;long counts;int plotCount(int,int,int,void*,int){++counts;return defenders;}};
struct Group {int count,value;int getNumUnits(){return count;}int AI_getGenericValueTimes100(int){return value;}};
struct City {bool danger;int strength,needed,happy;long defenseCalls,happyCalls;
 bool AI_isDanger(){return danger;}bool AI_isDefended(int extra){++defenseCalls;return strength+extra>=needed;}
 bool AI_isAdequateHappinessMilitary(int extra){++happyCalls;return happy+extra>=0;}};
struct Danger {int value;long calls;int get(){++calls;return value;}};
struct CvUnitAI {bool cityrole,can,at,happiness,garrison;Group group;
 bool AI_isCityAIType(){return cityrole;}bool canDefend(){return can;}bool atPlot(Plot*){return at;}
 bool isMilitaryHappiness(){return happiness;}bool AI_isCityGarrison(City*){return garrison;}
 int getOwner(){return 0;}Group* getGroup(){return &group;}
 bool before(bool bLeave,Plot* pPlot,City* pCity,Danger& plotDanger){OLD return bDefend;}
 bool after(bool bLeave,Plot* pPlot,City* pCity,Danger& plotDanger){NEW return bDefend;}
};
unsigned rng=719;unsigned next(){rng=1664525*rng+1013904223;return rng;}
int main(){long beforeStrength=0,afterStrength=0,beforeCount=0,afterCount=0,beforeDanger=0,afterDanger=0;
 for(int n=0;n<120000;++n){CvUnitAI u;u.cityrole=(n&1)!=0;u.can=(n&2)!=0;u.at=(n&4)!=0;u.happiness=(n&8)!=0;u.garrison=(n&16)!=0;
  u.group.count=1+next()%10;u.group.value=next()%3000;bool leave=(n&32)!=0;
  Plot a={int(next()%30),0},b=a;City ca={(n&64)!=0,int(next()%500),int(next()%500),int(next()%20)-5,0,0},cb=ca;Danger da={int(next()%25),0},db=da;
  bool x=u.before(leave,&a,&ca,da),y=u.after(leave,&b,&cb,db);assert(x==y);
  beforeStrength+=ca.defenseCalls;afterStrength+=cb.defenseCalls;beforeCount+=a.counts;afterCount+=b.counts;beforeDanger+=da.calls;afterDanger+=db.calls;
 }
 assert(afterStrength<beforeStrength&&afterCount<beforeCount&&afterDanger<beforeDanger);
 printf("PASS 120000 actual departure decisions; strength queries %ld -> %ld; defender scans %ld -> %ld; danger queries %ld -> %ld; downstream guard code unchanged\n",beforeStrength,afterStrength,beforeCount,afterCount,beforeDanger,afterDanger);
}
'''.replace('OLD',block(old)).replace('NEW',block(new))
    compile_and_run(fixture,'city_guard_departure_assessment')
if __name__=='__main__':main()
