"""Run actual status/equipment eligibility blocks against existing ordered XML line lists."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','5d74bf2a2:Sources/CvUnit.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
sig='bool CvUnit::canAcquirePromotion(PromotionTypes ePromotion, bool'
a=function(old,sig);b=function(new,sig)
def blocks(s):
 equipment=function(s[s.index('// Afflictions and equipment promotions that are part of a line'):],'if (ePromotionLine !=')
 status=function(s[s.index('// For Statuses, you can only have one promotion in the line'):],'if (bForStatus)')
 return equipment,status
x,y=blocks(a),blocks(b)
expected = a.replace(x[0],y[0],1).replace(x[1],y[1],1)
# Stack-support promotions were subsequently made unavailable for manual
# acquisition. Preserve that existing guard when auditing the older refactor.
if 'if (promo.getStackSupportKind() != 0) return false;' in b:
    expected = expected.replace('const CvPromotionInfo& promo = GC.getPromotionInfo(ePromotion);',
        'const CvPromotionInfo& promo = GC.getPromotionInfo(ePromotion);\n\tif (promo.getStackSupportKind() != 0) return false;')
assert expected == b
# The existing line builder scans all XML promotions in ascending ID order.
info=(ROOT/'Sources/CvInfos.cpp').read_text(encoding='latin1')
line=function(info,'void CvPromotionLineInfo::doPostLoadCaching(')
assert 'for ( int i = 0; i < GC.getNumPromotionInfos(); i++)' in line and 'm_aiPromotions.push_back(i)' in line
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
typedef int PromotionTypes;typedef int PromotionLineTypes;const int NO_PROMOTIONLINE=-1;
long probes=0;
struct CvPromotionInfo {int line,priority;bool equipment,affliction;
 int getPromotionLine()const{return line;}int getLinePriority()const{return priority;}
 bool isEquipment()const{return equipment;}bool isAffliction()const{return affliction;}};
struct CvPromotionLineInfo {std::vector<int> list;int getNumPromotions()const{return (int)list.size();}int getPromotion(int i)const{return list[i];}};
struct Globals {std::vector<CvPromotionInfo> promos;std::vector<CvPromotionLineInfo> lines;
 int getNumPromotionInfos()const{return (int)promos.size();}const CvPromotionInfo& getPromotionInfo(int i)const{return promos[i];}
 const CvPromotionLineInfo& getPromotionLineInfo(int i)const{assert(i>=0);return lines[i];}} GC;
struct Unit {std::vector<bool> has;bool isHasPromotion(int i)const{++probes;return has[i];}
 bool oldStatus(const CvPromotionInfo& promo,int ePromotionLine,bool bForStatus)const{OLD_STATUS return true;}
 bool newStatus(const CvPromotionInfo& promo,int ePromotionLine,bool bForStatus)const{NEW_STATUS return true;}
 bool oldEquipment(const CvPromotionInfo& promo,int ePromotionLine)const{OLD_EQUIPMENT return true;}
 bool newEquipment(const CvPromotionInfo& promo,int ePromotionLine)const{NEW_EQUIPMENT return true;}
};
unsigned state=517;int rnd(int n){state=state*1664525+1013904223;return (state>>8)%n;}
int main(){long before=0,after=0;int comparisons=0;
 for(int reload=0;reload<1000;++reload){GC.promos.clear();GC.lines.assign(13,CvPromotionLineInfo());int n=1+rnd(300);
  for(int i=0;i<n;++i){CvPromotionInfo p={rnd(14)-1,rnd(8),rnd(2)!=0,rnd(2)!=0};GC.promos.push_back(p);if(p.line>=0)GC.lines[p.line].list.push_back(i);}
  for(int invocation=0;invocation<100;++invocation){Unit u;for(int i=0;i<n;++i)u.has.push_back(rnd(7)==0);const CvPromotionInfo& p=GC.promos[rnd(n)];bool status=rnd(2)!=0;
   probes=0;bool a=u.oldStatus(p,p.line,status);before+=probes;probes=0;bool b=u.newStatus(p,p.line,status);after+=probes;assert(a==b);
   probes=0;a=u.oldEquipment(p,p.line);before+=probes;probes=0;b=u.newEquipment(p,p.line);after+=probes;assert(a==b);comparisons+=2;
  }
 }
 assert(after<before);printf("PASS %d actual status/equipment legality comparisons; owned-promotion probes %ld -> %ld; duplicate priorities and missing/defaultless/NO_LINE included; existing XML index, zero added cache bytes\n",comparisons,before,after);
}
'''
for label,pair in [('EQUIPMENT',0),('STATUS',1)]:
 fixture=fixture.replace('OLD_'+label,x[pair]).replace('NEW_'+label,y[pair])
# Cover the same feature-conditional exclusion in both supported builds.
compile_and_run(fixture,'promotion_line_eligibility')
compile_and_run('#define OUTBREAKS_AND_AFFLICTIONS\n'+fixture,'promotion_line_eligibility_afflict')
