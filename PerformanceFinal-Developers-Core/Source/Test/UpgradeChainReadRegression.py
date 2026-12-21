"""Run the actual complete upgrade selector without copying immutable XML lists."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','5d74bf2a2:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
sig='bool CvUnitAI::AI_upgrade('
a=function(old,sig);b=function(new,sig)
assert a.replace('std::vector<int> upgradeChain =','const std::vector<int>& upgradeChain =',1)==b
info=(ROOT/'Sources/CvUnitInfo.cpp').read_text(encoding='latin1')
getter=function(info,'const std::vector<int>& CvUnitInfo::getUnitUpgradeChain() const')
assert 'return m_aiUnitUpgradeChain;' in getter
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <new>
long allocations=0;
void* operator new(size_t n)throw(std::bad_alloc){++allocations;void* p=malloc(n?n:1);if(!p)throw std::bad_alloc();return p;}
void operator delete(void* p)throw(){free(p);}
#define PROFILE_FUNC()
#define FAssertMsg(x,y) assert(x)
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
typedef int UnitAITypes;typedef int UnitTypes;const int NO_UNITAI=-1,NO_UNIT=-1;
int gUnitLogLevel=0;
void logBBAI(const char*,...){}
struct Name {const wchar_t* GetCString()const{return L"unit";}};
struct CvArea {} region;
struct CvUnitInfo {std::vector<int> m_aiUnitUpgradeChain;bool excluded;
 const std::vector<int>& getUnitUpgradeChain()const{return m_aiUnitUpgradeChain;}
 bool getNotUnitAIType(int)const{return excluded;}const wchar_t* getDescription()const{return L"unit";}};
struct CvPlayerAI {std::vector<int> values;int AI_unitValue(int i,int,const CvArea*)const{return values[i];}} player;
#define GET_PLAYER(x) player
struct Game {unsigned seed;int getSorenRandNum(int n,const char*){seed=seed*1664525+1013904223;return (seed>>8)%n;}};
struct Globals {std::vector<CvUnitInfo> info;Game game;
 const CvUnitInfo& getUnitInfo(int i)const{return info[i];}Game& getGame(){return game;}} GC;
struct CvUnitAI {std::vector<bool> eligible;int chosen;
 int getUnitType()const{return 0;}int getOwner()const{return 0;}int AI_getUnitAIType()const{return 3;}
 const CvArea* area()const{return &region;}int getX()const{return 0;}int getY()const{return 0;}Name getName(int)const{return Name();}
 bool canUpgrade(int i)const{return eligible[i];}bool upgrade(int i){chosen=i;return true;}
 bool oldSelect();bool newSelect();
};
OLD
NEW
unsigned state=57;int rnd(int n){state=state*1664525+1013904223;return (state>>8)%n;}
int main(){GC.info.resize(100);player.values.resize(100);long before=0,after=0;
 for(int trial=0;trial<30000;++trial){GC.info[0].m_aiUnitUpgradeChain.clear();int count=rnd(99);CvUnitAI u;
  for(int i=0;i<100;++i){GC.info[i].excluded=rnd(6)==0;player.values[i]=rnd(1000);u.eligible.push_back(rnd(3)!=0);if(i>0&&i<=count)GC.info[0].m_aiUnitUpgradeChain.push_back(i);}
  unsigned seed=state;GC.game.seed=seed;u.chosen=-1;allocations=0;bool a=u.oldSelect();before+=allocations;int choice=u.chosen;unsigned end=GC.game.seed;
  GC.game.seed=seed;u.chosen=-1;allocations=0;bool b=u.newSelect();after+=allocations;assert(a==b&&choice==u.chosen&&end==GC.game.seed);
 }
 assert(after==0&&before>0);printf("PASS 30000 actual upgrade selectors, identical candidate order/choice/random state; XML-list allocations %ld -> %ld; no added cache\n",before,after);
}
'''.replace('OLD',a.replace('bool CvUnitAI::AI_upgrade(','bool CvUnitAI::oldSelect(',1)).replace('NEW',b.replace('bool CvUnitAI::AI_upgrade(','bool CvUnitAI::newSelect(',1))
compile_and_run(fixture,'upgrade_chain_read')
