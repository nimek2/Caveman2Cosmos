"""Execute the shared XML catalog, including same-count replacement/reset."""
from NativeRegression import ROOT, function, compile_and_run
source = (ROOT/'Sources/CvGlobals.cpp').read_text(encoding='latin1')
fixture = r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
typedef int UnitTypes;typedef int BonusTypes;typedef int UnitAITypes;
enum {NUM_UNITAI_TYPES=23};
#define FASSERT_BOUNDS(a,b,v) assert((v)>=(a)&&(v)<(b))
namespace algo {template<class C>bool any_of_equal(const C& c,int v){return std::find(c.begin(),c.end(),v)!=c.end();}}
struct CvUnitInfo {
 int required;std::vector<int> optional,production;bool roles[NUM_UNITAI_TYPES];
 int getPrereqAndBonus()const{return required;}
 const std::vector<int>&getPrereqOrBonuses()const{return optional;}
 int getBonusProductionModifier(int b)const{return production[b];}
 bool getUnitAIType(int r)const{return roles[r];}
};
struct cvInternalGlobals {
 int bonuses;std::vector<CvUnitInfo> units;
 mutable std::vector<std::vector<int> > m_bonusAssociatedUnits;
 int getNumBonusInfos()const{return bonuses;}int getNumUnitInfos()const{return int(units.size());}
 const CvUnitInfo&getUnitInfo(int u)const{return units[u];}
 const std::vector<int>&getBonusAssociatedUnits(int)const;
 const std::vector<int>&getRoleAssociatedUnits(int)const;
 void cacheUnitAssociations()const;
};
'''
for signature in ('const std::vector<UnitTypes>& cvInternalGlobals::getBonusAssociatedUnits(',
                  'const std::vector<UnitTypes>& cvInternalGlobals::getRoleAssociatedUnits(',
                  'void cvInternalGlobals::cacheUnitAssociations('):
    fixture += function(source, signature)+'\n'
fixture += r'''
unsigned seed=124;int rnd(int n){seed=seed*1664525u+1013904223u;return(seed>>8)%n;}
int main(){long queries=0;
 for(int world=0;world<700;++world){cvInternalGlobals gc;gc.bonuses=rnd(21);gc.units.resize(rnd(300));
  for(int replacement=0;replacement<3;++replacement){
   for(size_t u=0;u<gc.units.size();++u){CvUnitInfo& info=gc.units[u];info.required=rnd(gc.bonuses+1)-1;info.optional.clear();info.production.assign(gc.bonuses,0);
    for(int b=0;b<gc.bonuses;++b){if(rnd(17)==0)info.optional.push_back(b);info.production[b]=rnd(13)==0?rnd(11)-5:0;}
    for(int r=0;r<NUM_UNITAI_TYPES;++r)info.roles[r]=rnd(8)==0;
   }
   gc.m_bonusAssociatedUnits.clear();
   for(int repeat=0;repeat<4;++repeat){
    for(int r=0;r<NUM_UNITAI_TYPES;++r){std::vector<int> expected;
     for(size_t u=0;u<gc.units.size();++u)if(gc.units[u].roles[r])expected.push_back(int(u));
     assert(expected==gc.getRoleAssociatedUnits(r));++queries;
    }
    for(int b=0;b<gc.bonuses;++b){std::vector<int> expected;
     for(size_t u=0;u<gc.units.size();++u){const CvUnitInfo& info=gc.units[u];if(info.required==b||algo::any_of_equal(info.optional,b)||info.production[b])expected.push_back(int(u));}
     assert(expected==gc.getBonusAssociatedUnits(b));++queries;
    }
   }
  }
 }
 printf("PASS %ld actual XML catalog queries: bonus/role rows, native order, empty XML and same-count replacements\n",queries);
}
'''
assert 'm_bonusAssociatedUnits.clear();' in function(source, 'void cvInternalGlobals::updateReplacements(')
assert 'm_bonusAssociatedUnits.clear();' in function(source, 'void cvInternalGlobals::deleteInfoArrays(')
compile_and_run(fixture, 'xml_unit_associations')
