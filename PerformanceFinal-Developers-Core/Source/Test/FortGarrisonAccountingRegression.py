"""Run actual fort role count, minimum hold gates, and stationed-supply filter."""
from NativeRegression import ROOT,function,compile_and_run
text=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
regular=function(text,'bool CvUnitAI::AI_guardFort(')
minimum=function(text,'bool CvUnitAI::AI_guardFortMinDefender(')
holdSignature='if (plot()->getOwner() == getOwner())'
holds=[function(body,holdSignature) for body in (regular,minimum)]
helper=function(text,'int fortDepartingCityDefenders(')
role=function(text,'bool CvUnitAI::AI_isCityAIType() const').replace('CvUnitAI::AI_isCityAIType','CvUnit::AI_isCityAIType')
puf=function((ROOT/'Sources/CvGameCoreUtils.cpp').read_text(encoding='latin1'),'bool PUF_isCityAIType(')
a=regular.index('const int stationedDefenders = pLoopPlot->plotCount(')
b=regular.index(';',regular.index('int iValue =',a))+1
deficit=regular[a:b]
assert regular.index('int iValue =',a)<regular.index('if (iValue > 0)',a)<regular.index('plotSet.Populate',a)
fixture=r'''
#include <vector>
#include <cstdio>
#include <cassert>
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
#define PATH_OPP_DEFENDER_OUTCOME(x)
enum {UNITAI_CITY_DEFENSE,UNITAI_CITY_COUNTER,UNITAI_CITY_SPECIAL,UNITAI_RESERVE,UNITAI_PILLAGE_COUNTER,UNITAI_PROPERTY_CONTROL,UNITAI_ATTACK,UNITAI_WORKER};
enum {NO_IMPROVEMENT=-1,MISSION_SKIP=1,MISSIONAI_GUARD_BONUS=6};typedef int ImprovementTypes;
struct CvUnit {int kind;int AI_getUnitAIType()const{return kind;}bool AI_isCityAIType()const;};
'''+role+'\n'+puf+r'''
struct CvPlot {int owner,improvement,present,needed;int getOwner()const{return owner;}
 int getMilitaryImprovementType()const{return improvement;}int getImprovementType()const{return improvement;}
 int plotCount(bool(*)(const CvUnit*,int,int,const CvUnit*),int,int,const CvUnit*,int)const{return present;}};
static int groupScans;
struct CvSelectionGroup {std::vector<const CvUnit*> members;int orders;
 const std::vector<const CvUnit*>& units()const{++groupScans;return members;}
 void pushMission(int m,int,int,int,bool,bool,int ai,const CvPlot*){assert(m==MISSION_SKIP&&ai==MISSIONAI_GUARD_BONUS);++orders;}};
struct Improvement {int kind;bool isMilitaryStructure()const{return kind==1;}bool isUpgradeRequiresFortify()const{return kind==2;}};
struct Globals {Improvement types[3];Globals(){for(int i=0;i<3;++i)types[i].kind=i;}
 const Improvement& getImprovementInfo(int i)const{return types[i];}} GC;
'''+helper+r'''
struct CvUnitAI {CvPlot center;CvSelectionGroup group;int getOwner()const{return 3;}CvPlot* plot(){return &center;}
 CvSelectionGroup* getGroup(){return &group;}int AI_getPlotDefendersNeeded(const CvPlot* p,int)const{return p->needed;}
 bool regularHold();bool minimumHold();int vacancy(const CvPlot*);};
'''
for name,body in zip(('regularHold','minimumHold'),holds):
    fixture+='bool CvUnitAI::'+name+'(){\n'+body+'\nreturn false;}\n'
fixture+='int CvUnitAI::vacancy(const CvPlot* pLoopPlot){'+deficit+'\nreturn iValue;}\n'
fixture+=r'''
int main(){int cases=0;
 for(int size=1;size<=8;++size)for(int bits=0;bits<32;++bits)for(int others=0;others<9;++others)
 for(int need=0;need<7;++need)for(int improvement=-1;improvement<3;++improvement)for(int owner=0;owner<3;++owner){
  CvUnitAI u;CvUnit members[8];int departing=0;
  for(int i=0;i<size;++i){members[i].kind=(bits&(1<<(i%5)))?i%6:UNITAI_ATTACK;u.group.members.push_back(&members[i]);if(members[i].kind<6)++departing;}
  u.center.present=departing+others;u.center.needed=need;u.center.improvement=improvement;u.center.owner=owner==0?3:owner==1?7:-1;
  bool eligible=owner==0&&improvement==1;
  bool oldHold=u.center.present<=need;
  bool regularExpected=eligible&&(oldHold||others<need);
  u.group.orders=0;groupScans=0;assert(u.regularHold()==regularExpected);assert(u.group.orders==(regularExpected?1:0));
  if(!eligible||oldHold)assert(groupScans==0);
  bool minEligible=owner==0&&(improvement==1||improvement==2);
  bool minExpected=minEligible&&(u.center.present<=1||others<1);
  u.group.orders=0;groupScans=0;assert(u.minimumHold()==minExpected);assert(u.group.orders==(minExpected?1:0));
  if(!minEligible||u.center.present<=1)assert(groupScans==0);
  assert(u.vacancy(&u.center)==need-u.center.present);++cases;
 }
 printf("PASS %d actual fort accounting cases: all six city-AI roles, mixed groups, whole-group departure preserves minimum, stationed guards reduce target demand, military/fortify layers, ownership, no path/cache/RNG or redundant group scan\n",cases);
}
'''
compile_and_run(fixture,'fort_garrison_accounting')
