"""A property handler that switches role and issues SKIP must return handled."""
import subprocess,sys
from NativeRegression import ROOT,function,compile_and_run
BASE='33a2f743d'
before=subprocess.check_output(['git','show',BASE+':Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
after=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
def block(s):return function(function(s,'bool CvUnitAI::AI_fulfillPropertyControlNeed('),'if (BestProperty == NO_PROPERTY)')
a,b=block(before),block(after)
# The empty-role fix is independent of the later safe movement dispatch fix.
# Normalize only that exact dispatch argument; all other behavior must match.
def normalize_dispatch(text):
    return text.replace('MOVE_WITH_CAUTION, false, false, MISSIONAI_PROPERTY_CONTROL_RESPONSE',
                        'MOVE_IGNORE_DANGER, false, false, MISSIONAI_PROPERTY_CONTROL_RESPONSE')
assert function(before,'bool CvUnitAI::AI_fulfillPropertyControlNeed(').replace(a,'EMPTY')==normalize_dispatch(function(after,'bool CvUnitAI::AI_fulfillPropertyControlNeed(').replace(b,'EMPTY'))
fixture=r"""
#include <cassert>
#include <cstdio>
#define NO_PROPERTY -1
#define UNITAI_RESERVE 7
#define MISSION_SKIP 1
#define NO_MISSIONAI -1
int gUnitLogLevel=0;
struct CvWString{const wchar_t* value;CvWString():value(L""){}int length(){return 0;}const wchar_t* GetCString(){return value;}CvWString& operator=(const wchar_t* p){value=p;return *this;}};
struct Info{const wchar_t* getType(){return L"UNITAI_RESERVE";}};
struct Globals{Info getUnitAIInfo(int){return Info();}}GC;
struct Player{const wchar_t* getCivilizationDescription(int){return L"Civ";}}player;
#define GET_PLAYER(x) player
void logAiEvaluations(int,const char*,...){}
struct Group{int orders;void pushMission(int m,int,int,int,bool,bool,int){assert(m==MISSION_SKIP);++orders;}};
struct Unit{Group g;int role,contracts;CvWString m_szName;
 void AI_setUnitAIType(int r){role=r;}int AI_getUnitAIType(){return role;}int getOwner(){return 0;}
 Group* getGroup(){return &g;}CvWString getName(int){return CvWString();}
 bool old(int BestProperty){OLD;return false;}bool current(int BestProperty){NEW;return false;}
};
int main(){int wrongOld=0,wrongNew=0,cases=0;
 for(int r=0;r<10000;++r)for(int log=0;log<2;++log)for(int role=0;role<3;++role){
 gUnitLogLevel=log?4:0;Unit a;a.role=role;a.g.orders=0;a.contracts=0;Unit b=a;
 bool x=a.old(NO_PROPERTY),y=b.current(NO_PROPERTY);
 if(!x)++a.contracts;if(!y)++b.contracts;
 assert(a.role==UNITAI_RESERVE&&b.role==UNITAI_RESERVE&&a.g.orders==1&&b.g.orders==1);
 wrongOld+=a.contracts;wrongNew+=b.contracts;++cases;
 }
 assert(wrongOld==cases);assert(EXPECT?wrongNew==0:wrongNew==wrongOld);
 printf("PASS %d actual empty-property actions; erroneous caller continuation %d -> %d; same role change and SKIP\n",cases,wrongOld,wrongNew);
}
""".replace('OLD',a).replace('NEW',b).replace('EXPECT','0' if '--reproduce' in sys.argv else '1')
compile_and_run(fixture,'PropertyActionContractRegression')
