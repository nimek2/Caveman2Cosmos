"""RI-style category index versus the actual prior batched provider scan."""
import contextlib,io,runpy,re,subprocess
import NativeRegression as native
from NativeRegression import ROOT,function,compile_and_run
held=[];original=native.compile_and_run
try:
 native.compile_and_run=lambda code,name:held.append(code)
 with contextlib.redirect_stdout(io.StringIO()):runpy.run_path(str(ROOT/'Test/StackPromotionsNewAidRegression.py'))
finally:native.compile_and_run=original
cpp=held[0].split('int main(){setup();',1)[0]
old=subprocess.check_output(['git','show','821477551:Sources/StackPromotions.cpp'],cwd=ROOT,text=True)
cpp+=function(old,'Pool& pool(').replace('Pool& pool(', 'Pool& poolBefore(',1)+'\n'
cpp+=function(old,'Effects calculate(').replace('Effects calculate(', 'Effects calculateBefore(',1).replace('pool(r,','poolBefore(r,')+'\n'
cpp='unsigned long classQueries=0,ruleQueries=0;\n'+cpp
cpp=cpp.replace('bool isHasUnitCombat(int c)const{','bool isHasUnitCombat(int c)const{++classQueries;',1)
at=cpp.index('{',cpp.index('bool providerRules('))+1;cpp=cpp[:at]+'++ruleQueries;'+cpp[at:]
ids=','.join(dict.fromkeys(re.findall(r'case (\d+):',cpp)))
cpp+=r'''
#include <ctime>
bool equal(const Effects&a,const Effects&b){if(a.count!=b.count)return false;for(int i=0;i<NUM_STATS;++i)if(a.stats[i]!=b.stats[i])return false;for(int i=0;i<a.count;++i)if(a.promotions[i]!=b.promotions[i])return false;return true;}
void compare(Runtime&a,Runtime&b,int team,CvUnit&receiver){Pool old=poolBefore(a,home,team);const Pool&now=pool(b,home,team);assert(old.strength==now.strength&&old.count[0]==now.count[0]&&old.count[1]==now.count[1]);assert(equal(calculateBefore(a,receiver,home),calculate(b,receiver,home)));}
int main(){setup();int types[]={TYPES};
 for(std::map<int,Profile>::const_iterator p=ruleProfiles.begin();p!=ruleProfiles.end();++p)active.profiles.push_back(p->second);
 Runtime a=active,b=active;std::vector<CvUnit>units;units.reserve(300);
 for(int i=0;i<240;++i){CvUnit u=unit(types[i%(sizeof(types)/sizeof(types[0]))]);u.team=i%4;u.strength=1+(i*47)%1000;units.push_back(u);}
 home.occupants.clear();for(size_t i=0;i<units.size();++i)home.occupants.push_back(&units[i]);
 for(int i=0;i<4000;++i){CvUnit&u=units[i%units.size()];u.cargo=i%13==0;u.dead=i%17==0;u.delayed=i%19==0;u.defensive=i%2!=0;u.strength=i%11==0?-10:1+i%800;
  if(i%3==0)u.classes.clear();else u.classes=unit(u.type).classes;
  // Live category gain/loss, including categories absent from the UnitInfo.
  if(i%5==0)u.classes.push_back(i%GC.getNumUnitCombatInfos());
  UnitCombatKeyedInfo disabled;u.classes.keyed[-1]=disabled;u.classes.keyed[GC.getNumUnitCombatInfos()+10]=disabled;
  ++home.revision;compare(a,b,i%4,units[(i*31)%units.size()]);
 }
 // Empty/missing tiers, highest mask bit, and generic overflow without truncation.
 a.profiles.clear();b.profiles.clear();++home.revision;compare(a,b,0,units[0]);
 for(int n=1;n<=48;++n){Profile p=active.profiles[(n-1)%active.profiles.size()];if(n%7==0)p.levels[0]=NO_PROMOTION;a.profiles.push_back(p);b.profiles.push_back(p);++home.revision;compare(a,b,0,units[0]);}
 assert(a.profiles.size()==48&&!prepareProviderIndex(b));
 // XML reload/reset is a fresh Runtime; ALL-only and explicit-type-only rules.
 Runtime saved=active;int promo=active.profiles[0].levels[0];CvPromotionInfo savedRule=GC.promos[promo];
 for(int mode=0;mode<3;++mode){a=Runtime();b=Runtime();a.combatant=b.combatant=active.combatant;a.navalCombatant=b.navalCombatant=active.navalCombatant;a.recon=b.recon=active.recon;a.explorer=b.explorer=active.explorer;
  Profile p=active.profiles[0];p.units.clear();GC.promos[promo].providers.clear();GC.promos[promo].all.clear();GC.promos[promo].deny.clear();
  if(mode==0)GC.promos[promo].all.push_back(active.combatant);
  if(mode==1)p.units.push_back(units[0].type);
  if(mode==2){GC.promos[promo].providers.push_back(active.combatant);GC.promos[promo].deny.push_back(active.combatant);}
  a.profiles.push_back(p);b.profiles.push_back(p);++home.revision;compare(a,b,0,units[0]);
 }
 // A carrier's cargo domain and actual aircraft can change without a new type.
 GC.promos[promo]=savedRule;GC.promos[promo].providers.clear();GC.promos[promo].all.clear();GC.promos[promo].deny.clear();GC.promos[promo].carrier=true;GC.promos[promo].domain=DOMAIN_SEA;
 a=saved;b=saved;a.profiles.resize(1);b.profiles.resize(1);a.profiles[0]=b.profiles[0]=active.profiles[0];a.profiles[0].units.clear();b.profiles[0].units.clear();
 CvUnit carrier=unit(types[0]);carrier.domain=DOMAIN_SEA;carrier.classes.push_back(active.navalCombatant);carrier.cargoDomain=DOMAIN_AIR;carrier.loaded=true;
 CvUnit plane;plane.domain=DOMAIN_AIR;plane.transport=&carrier;plane.strength=10;
 home.occupants.clear();home.occupants.push_back(&carrier);home.occupants.push_back(&plane);
 for(int mode=0;mode<6;++mode){plane.dead=mode==1;plane.suicide=mode==2;carrier.loaded=mode!=3;carrier.cargoDomain=mode==4?-1:DOMAIN_AIR;carrier.cargo=mode==5;++home.revision;compare(a,b,0,carrier);}
 GC.promos[promo]=savedRule;
 // Working-set comparison against the most recent implementation, not RI or
 // the earlier pre-batching baseline. Time is reported, never asserted.
 a=saved;b=saved;home.occupants.clear();for(size_t i=0;i<units.size();++i){units[i]=unit(units[i].type);units[i].team=i%4;home.occupants.push_back(&units[i]);}
 volatile long long checksum=0;classQueries=ruleQueries=0;clock_t start=clock();
 for(int i=0;i<20000;++i){++home.revision;checksum+=poolBefore(a,home,i%4).strength[0];}
 double before=double(clock()-start)/CLOCKS_PER_SEC;unsigned long oldRules=ruleQueries,oldClasses=classQueries;
 classQueries=ruleQueries=0;start=clock();
 for(int i=0;i<20000;++i){++home.revision;checksum+=pool(b,home,i%4).strength[0];}
 double after=double(clock()-start)/CLOCKS_PER_SEC;
 assert(ruleQueries<oldRules/2&&classQueries<oldClasses);
 unsigned bytes=sizeof(ProviderIndex)+unsigned(b.providerIndex.levels.capacity()*sizeof(PromotionTypes)+(b.providerIndex.classes.capacity()+b.providerIndex.units.capacity())*sizeof(unsigned));
 printf("PASS 4000 differential live-category pools and full Effects; 0..48 profiles (bit31 and generic overflow), missing tiers, ALL-only, explicit types, exclusions, cargo-domain/aircraft changes. Recent batched scan vs category index: 20000 rebuilds %.6f -> %.6f s; providerRules %lu -> %lu; category membership lookups %lu -> %lu; index payload %u bytes per reader, no unit/plot/city/save fields.\n",before,after,oldRules,ruleQueries,oldClasses,classQueries,bytes);
}
'''
compile_and_run(cpp.replace('TYPES',ids),'stack_category_index')
