"""Execute the shared XML catalog, including same-count replacement/reset."""
from NativeRegression import ROOT, function, compile_and_run
import subprocess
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
 int required,conscription;std::vector<int> optional,production;bool roles[NUM_UNITAI_TYPES];
 int getConscriptionValue()const{return conscription;}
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
 const std::vector<int>&getConscriptableUnits()const;
 void cacheUnitAssociations()const;
};
'''
for signature in ('const std::vector<UnitTypes>& cvInternalGlobals::getBonusAssociatedUnits(',
                  'const std::vector<UnitTypes>& cvInternalGlobals::getRoleAssociatedUnits(',
                  'const std::vector<UnitTypes>& cvInternalGlobals::getConscriptableUnits(',
                  'void cvInternalGlobals::cacheUnitAssociations('):
    fixture += function(source, signature)+'\n'
fixture += r'''
cvInternalGlobals GC;
#define PROFILE_EXTRA_FUNC()
const int NO_UNIT=-1;
bool unitAIRequiresXMLAssignment(int role){return role>1;}
struct CvCity {std::vector<bool> available;mutable long checks;CvCity():checks(0){}
 bool canTrain(int u)const{++checks;return available[u];}
 UnitTypes beforeDraft()const;UnitTypes afterDraft()const;
 struct fn {struct Test {int u;bool operator()(const CvCity*c)const{return c->available[u];}};
 static Test canTrain(int u){Test t;t.u=u;return t;}};
};
namespace algo {template<class C,class F>bool none_of(const C& c,const F& f){for(size_t i=0;i<c.size();++i)if(f(c[i]))return false;return true;}}
struct CvPlayer {std::vector<CvCity*> towns;
 const std::vector<CvCity*>&cities()const{return towns;}
 int AI_unitValue(int u,int r,const void*)const{return !unitAIRequiresXMLAssignment(r)||GC.units[u].roles[r]?(u*37+r*19)%100:0;}
 UnitTypes before(int)const;UnitTypes after(int)const;
};
'''
old = subprocess.check_output(['git','show','87afd1999:Sources/CvPlayer.cpp'],cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1')
for text,name in ((old,'before'),(new,'after')):
    fixture += function(text,'UnitTypes CvPlayer::getBestUnitType(').replace('::getBestUnitType(', '::'+name+'(')+'\n'
fixture += '\n#define foreach_(decl,range) for(decl:range)\n'
oldCity=subprocess.check_output(['git','show','98bf0a166:Sources/CvCity.cpp'],cwd=ROOT).decode('latin1')
newCity=(ROOT/'Sources/CvCity.cpp').read_text(encoding='latin1')
for text,name in ((oldCity,'beforeDraft'),(newCity,'afterDraft')):
    fixture += function(text,'UnitTypes CvCity::getConscriptUnit(').replace('::getConscriptUnit(', '::'+name+'(')+'\n'
fixture += r'''
unsigned seed=124;int rnd(int n){seed=seed*1664525u+1013904223u;return(seed>>8)%n;}
int main(){long queries=0;
 for(int world=0;world<700;++world){cvInternalGlobals gc;gc.bonuses=rnd(21);gc.units.resize(rnd(300));
  for(int replacement=0;replacement<3;++replacement){
   for(size_t u=0;u<gc.units.size();++u){CvUnitInfo& info=gc.units[u];info.required=rnd(gc.bonuses+1)-1;info.optional.clear();info.production.assign(gc.bonuses,0);info.conscription=rnd(7)==0?rnd(30):-1;
    for(int b=0;b<gc.bonuses;++b){if(rnd(17)==0)info.optional.push_back(b);info.production[b]=rnd(13)==0?rnd(11)-5:0;}
    for(int r=0;r<NUM_UNITAI_TYPES;++r)info.roles[r]=rnd(8)==0;
   }
   gc.m_bonusAssociatedUnits.clear();
   for(int repeat=0;repeat<4;++repeat){
    std::vector<int> draft;for(size_t u=0;u<gc.units.size();++u)if(gc.units[u].conscription>0)draft.push_back(int(u));
    assert(draft==gc.getConscriptableUnits());++queries;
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
 long selections=0,drafts=0,oldChecks=0,newChecks=0;
 for(int world=0;world<500;++world){GC.bonuses=0;GC.units.resize(rnd(400));GC.m_bonusAssociatedUnits.clear();
  CvPlayer player;std::vector<CvCity> cities(rnd(5));
  for(size_t c=0;c<cities.size();++c){cities[c].available.resize(GC.units.size());player.towns.push_back(&cities[c]);}
  for(size_t u=0;u<GC.units.size();++u){GC.units[u].required=-1;GC.units[u].production.clear();GC.units[u].optional.clear();GC.units[u].conscription=rnd(7)==0?rnd(30):-1;
   for(int r=0;r<NUM_UNITAI_TYPES;++r)GC.units[u].roles[r]=rnd(8)==0;
   for(size_t c=0;c<cities.size();++c)cities[c].available[u]=rnd(11)==0;
  }
  for(int repeat=0;repeat<3;++repeat){for(int r=0;r<NUM_UNITAI_TYPES;++r){assert(player.before(r)==player.after(r));++selections;}
   for(size_t c=0;c<cities.size();++c){CvCity&city=cities[c];city.checks=0;const int expected=city.beforeDraft();oldChecks+=city.checks;city.checks=0;
    assert(city.afterDraft()==expected);newChecks+=city.checks;++drafts;}
   for(size_t c=0;c<cities.size();++c)for(size_t u=0;u<GC.units.size();++u)if(rnd(13)==0)cities[c].available[u]=!cities[c].available[u];
  }
 }
 printf("PASS %ld actual XML catalog queries: bonus/role rows, native order, empty XML and same-count replacements\n",queries);
 printf("PASS %ld actual player selectors: exact winners/ties, empty/undefined roles and live availability changes\n",selections);
 printf("PASS %ld actual draft selectors: same winners/ties and live availability; eligibility checks %ld -> %ld\n",drafts,oldChecks,newChecks);
}
'''
assert 'm_bonusAssociatedUnits.clear();' in function(source, 'void cvInternalGlobals::updateReplacements(')
assert 'm_bonusAssociatedUnits.clear();' in function(source, 'void cvInternalGlobals::deleteInfoArrays(')
compile_and_run(fixture, 'xml_unit_associations')
