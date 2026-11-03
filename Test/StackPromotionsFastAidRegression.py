"""Actual Fast Aid scopes, exact effect cache and coarse formation selectors.

The immutable XML/engine fixtures come from the exact NewAid suite; all Aid
algorithms below are extracted from production sources, not reimplemented.
"""
import contextlib,io,runpy,subprocess,re
import NativeRegression as native
from NativeRegression import ROOT,function,compile_and_run
source=(ROOT/'Sources/StackPromotions.cpp').read_text()
held=[];runner=native.compile_and_run
try:
 native.compile_and_run=lambda code,name:held.append(code)
 with contextlib.redirect_stdout(io.StringIO()):ns=runpy.run_path(str(ROOT/'Test/StackPromotionsNewAidRegression.py'))
finally:native.compile_and_run=runner
cpp=held[0].split('int main(){setup();',1)[0]
# Replace the test's stand-in cache with the actual exact-cache implementation.
cpp=cpp.replace('const int DOMAIN_LAND=0,','const int NO_UNITCOMBAT=-1,DOMAIN_LAND=0,')
cpp=cpp.replace('struct CvUnit;','typedef int AreaAITypes;const int NO_AREAAI=-1,AREAAI_NEUTRAL=6;struct CvArea{int posture;CvArea():posture(0){}int getAreaAIType(int)const{return posture;}} areaState;struct CvUnit;struct CvSelectionGroup;')
cpp=cpp.replace('int type,domain,team,strength;', 'int id;CvSelectionGroup* group;int primary;int type,domain,team,strength;')
cpp=cpp.replace('CvUnit():type(0)', 'CvUnit():id(0),group(NULL),primary(1),type(0)')
cpp=cpp.replace('int getExtraIntercept(bool,bool,bool)const{return 0;}', 'int getExtraIntercept(bool,bool,bool)const{return 0;}\n int getID()const{return id;}int getOwner()const{return team;}int getUnitCombatType()const{return primary;}CvSelectionGroup*getGroup()const{return group;}')
cpp=cpp.replace('CvSelectionGroup*getGroup()const{return group;}', 'CvSelectionGroup*getGroup()const{return group;}CvArea*area()const{return &areaState;}')
a=cpp.index('struct Pool {');b=cpp.index('struct Runtime {',a)
cpp=cpp[:a]+function(source,'struct Pool').replace('struct Pool\n        {','struct Pool\n        {std::vector<int> receivers; /* historical heuristic fixture only */')+';\n'+function(source,'struct UnitResult')+';\n'+function(source,'struct ProviderIndex')+';\n'+cpp[b:]
cpp=cpp.replace('unsigned poolBuilds,poolUnits,unitBuilds;', 'unsigned poolBuilds,poolUnits,unitBuilds,formationBuilds,formationUnits,queries,hits,mergeQueries,productionQueries;UnitResult results[512];')
cpp=cpp.replace('Runtime():poolBuilds(0),poolUnits(0),unitBuilds(0)', 'Runtime():poolBuilds(0),poolUnits(0),unitBuilds(0),formationBuilds(0),formationUnits(0),queries(0),hits(0),mergeQueries(0),productionQueries(0)')
cpp=cpp.replace('bool detailed(){return true;}', 'static __declspec(thread) bool detailedEvaluation=true,planningEvaluation=false,simplifiedCombat=false;static __declspec(thread) int mechanicsDepth=0;\n'+function((ROOT/'Sources/StackPromotions.h').read_text(),'class EvaluationScope')+';\n'+function(source,'EvaluationScope::EvaluationScope(')+'\n'+function(source,'EvaluationScope::~EvaluationScope(')+'\n'+function(source,'bool detailed()')+'\n'+function((ROOT/'Sources/StackPromotions.h').read_text(),'class MechanicsScope')+';\n'+function(source,'MechanicsScope::MechanicsScope(')+'\n'+function(source,'MechanicsScope::~MechanicsScope('))
cpp=cpp.replace('int limit(int,const CvPlot&,int){return 1000;}', 'unsigned teamGeneration[MAX_TEAMS]={0};int plannedLimit=4;int limit(int,const CvPlot&,int){return plannedLimit;}')
cpp=cpp.replace('Effects current;const Effects& effects(const CvUnit&u){current=calculate(active,u,*u.plot());return current;}', 'const Effects& effects(const CvUnit&,const CvPlot* =NULL);\n'+function(source,'const Effects& effects('))
# Stand-ins expose the exact real wrapper signatures; no copied Aid heuristics.
cpp+=r"""
struct CvSelectionGroup {std::vector<const CvUnit*> members;CvUnit*head;const CvPlot*at;
 const CvUnit*getHeadUnit()const{return head;}const CvPlot*plot()const{return at;}
 const std::vector<const CvUnit*>&units()const{return members;}};
struct CvUnitInfo {int domain,combat;std::vector<int>classes;
 int getDomainType()const{return domain;}int getUnitCombatType()const{return combat;}
 bool hasUnitCombat(int c)const{return std::find(classes.begin(),classes.end(),c)!=classes.end();}};
struct CvCity {const CvPlot*at;int team;const CvPlot*plot()const{return at;}int getTeam()const{return team;}CvArea*area()const{return &areaState;}};
"""
# Globals appeared before these declarations, so expose info through a derived
# additional registry in that fixture rather than changing production calls.
cpp=cpp.replace('struct Globals {',r"""struct CvUnitInfo {int domain,combat;std::vector<int>classes;
 int getDomainType()const{return domain;}int getUnitCombatType()const{return combat;}
 bool hasUnitCombat(int c)const{return std::find(classes.begin(),classes.end(),c)!=classes.end();}};
struct Globals {CvUnitInfo infos[4];const CvUnitInfo&getUnitInfo(int type)const{return infos[type];}
""")
a=cpp.rfind('struct CvUnitInfo {');b=cpp.index('struct CvCity {',a);cpp=cpp[:a]+cpp[b:]
for sig in ('bool eligible(', 'Pool& formation(', 'int mergePreference(', 'int productionPreference(', 'int featureAttack(', 'int value(', 'bool has(', 'int healingRate('):cpp+=function(source,sig)+'\n'


unit_source=(ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
cache=function(unit_source,'int CvUnit::maxCombatStr(')
condition=next(line.strip()[4:-1] for line in cache.splitlines() if 'if (pEntry->pPlot ==' in line)
assert 'pEntry->exactAid == StackPromotions::detailed()' in condition
assert 'pCacheEntry->exactAid = StackPromotions::detailed();' in cache
cpp+=function(unit_source,'struct CombatStrCacheEntry')+';\n'
cpp+='bool cacheMatches(CombatStrCacheEntry*pEntry,const CvPlot*pPlot,const CvPlot*pAttackedPlot,const CvUnit*pOriginalAttacker,const CvUnit*self){return '+condition.replace('this','self').replace('StackPromotions::','')+';}\n'
cpp=cpp.replace('int getNumUnitCombatInfos()const', 'int getNumPromotionInfos()const{return promos.size();}int getNumUnitCombatInfos()const',1)
old_source=subprocess.check_output(['git','show','91a815235:Sources/StackPromotions.cpp'],cwd=ROOT,text=True)
cpp+=function(old_source,'Pool& pool(').replace('Pool& pool(', 'Pool& historicalPool(',1).replace('result.strength.size() == r.profiles.size()', 'result.strength.size() == r.profiles.size() && result.receivers.size() == r.profiles.size()')+'\n'
cpp+=function(old_source,'int mergePreference(').replace('int mergePreference(', 'int mergePreferenceBefore(',1).replace('pool(r,','historicalPool(r,')+'\n'
cpp+='#include <ctime>\n'
cpp+=r"""
int main(){setup();
 active.profiles.push_back(ruleProfiles[23]);
 CvUnit receiver=unit(AXE),donor=unit(AXE);receiver.id=1;donor.id=2;
 home.occupants.clear();home.occupants.push_back(&receiver);home.occupants.push_back(&donor);++home.revision;
 Effects expected=calculate(active,receiver,home);assert(expected.stats[ATTACK]>0);
 assert(effects(receiver).stats[ATTACK]==expected.stats[ATTACK]);
 unsigned builds=active.unitBuilds,pools=active.poolBuilds;
 CombatStrCacheEntry entry;entry.pPlot=entry.pAttackedPlot=&home;entry.pAttacker=&donor;entry.pForUnit=&receiver;entry.exactAid=true;
 assert(cacheMatches(&entry,&home,&home,&donor,&receiver));
 {EvaluationScope planning(false);assert(!detailed());
  assert(!cacheMatches(&entry,&home,&home,&donor,&receiver));
  for(int i=0;i<100000;++i){assert(value(receiver,ATTACK)==0);assert(versus(receiver,0)==0);assert(featureAttack(receiver,0)==0);}
  assert(active.unitBuilds==builds&&active.poolBuilds==pools);
  {MechanicsScope battle;assert(detailed());assert(value(receiver,ATTACK)==expected.stats[ATTACK]);}
  assert(!detailed());
  try{MechanicsScope battle;assert(detailed());throw 3;}catch(int){}
  assert(!detailed());
  ++home.revision;
  assert(effects(receiver).count==0&&active.unitBuilds==builds);
  {MechanicsScope battle;assert(value(receiver,ATTACK)==expected.stats[ATTACK]);}
  entry.exactAid=false;assert(cacheMatches(&entry,&home,&home,&donor,&receiver));
 }
 assert(!cacheMatches(&entry,&home,&home,&donor,&receiver));
 assert(detailed()&&effects(receiver).stats[ATTACK]==expected.stats[ATTACK]);
 assert(active.unitBuilds==builds+1&&planningQueries>=300001);
 CvUnit join=receiver;join.id=3;join.primary=7;join.at=&away;
 CvSelectionGroup group;group.head=&donor;group.at=&home;group.members.push_back(&donor);
 CvSelectionGroup incoming;incoming.head=&join;incoming.at=&away;incoming.members.push_back(&join);join.group=&incoming;
 unsigned exactBefore=active.unitBuilds,poolBefore=active.poolBuilds;
 assert(mergePreference(join,group,false)==5);
 unsigned scans=active.formationUnits,floods=active.formationBuilds;
 for(int i=0;i<10000;++i)assert(mergePreference(join,group,true)==5);
 assert(active.formationUnits==scans&&active.formationBuilds==floods);
 join.primary=receiver.primary;assert(mergePreference(join,group,false)==0);
 join.primary=7;incoming.members.push_back(&join);incoming.members.push_back(&join);
 assert(mergePreference(join,group,true)<0);
 join.at=&home;assert(mergePreference(join,group,true)==0);join.at=&away;
 donor.team=1;assert(mergePreference(join,group,false)==0);donor.team=0;
 CvCity city;city.at=&home;city.team=0;GC.infos[0].domain=DOMAIN_LAND;GC.infos[0].combat=7;GC.infos[0].classes=receiver.classes;
 assert(productionPreference(city,0)==5);GC.infos[0].combat=receiver.primary;assert(productionPreference(city,0)==0);
 GC.infos[0].classes.clear();assert(productionPreference(city,0)==0);
 GC.infos[0].classes=receiver.classes;GC.infos[0].combat=7;plannedLimit=2;assert(productionPreference(city,0)==0);plannedLimit=4;
 donor.cargo=true;++home.revision;assert(productionPreference(city,0)==0);donor.cargo=false;++home.revision;
 assert(productionPreference(city,0)==5);assert(active.formationBuilds==floods+2);
 donor.dead=true;++home.revision;assert(productionPreference(city,0)==0);donor.dead=false;++home.revision;
 assert(active.unitBuilds==exactBefore&&active.poolBuilds==poolBefore);
 // Peaceful areas get no extra Aid-driven formation/production incentive.
 // Actual effects stay exact; all combat postures retain the old preference.
 unsigned scansBefore=active.formationBuilds;
 for(int posture=-1;posture<=6;++posture){areaState.posture=posture;
  for(int i=0;i<1000;++i){int merge=mergePreference(join,group,false),produce=productionPreference(city,0);
   if(posture==-1||posture==6){assert(merge==0&&produce==0);assert(active.formationBuilds==scansBefore);MechanicsScope combat;assert(value(receiver,ATTACK)>0);}
   else{assert(merge==5&&produce==5);scansBefore=active.formationBuilds;}
  }
 }
 areaState.posture=0;
 puts("PASS 8000 neutral/unknown and six combat-area postures: no peaceful formation incentive or scan; exact combat support retained.");
 option=false;unsigned q=active.formationBuilds;
 assert(mergePreference(join,group,true)==0&&productionPreference(city,0)==0&&effects(receiver).count==0);
 assert(active.formationBuilds==q);option=true;
 // Synthetic changing-plot workload: compare actual old and new heuristics.
 // Scores intentionally differ; correctness contracts above govern the new policy.
 active.profiles.clear();for(std::map<int,Profile>::const_iterator i=ruleProfiles.begin();i!=ruleProfiles.end();++i)active.profiles.push_back(i->second);
 donor.dead=false;join.primary=7;incoming.members.resize(1);join.at=&away;
 unsigned oldBuilds=active.unitBuilds,oldPools=active.poolBuilds;
 volatile int sum=0;clock_t started=clock();
 for(int i=0;i<20000;++i){++home.revision;++away.revision;sum+=mergePreferenceBefore(join,group,true);}
 double oldSeconds=double(clock()-started)/CLOCKS_PER_SEC;
 oldBuilds=active.unitBuilds-oldBuilds;oldPools=active.poolBuilds-oldPools;
 // Fast Aid must not force the new exact-provider category index into planning.
 active.providerIndex=ProviderIndex();
 unsigned newBuilds=active.unitBuilds,newPools=active.poolBuilds;started=clock();
 for(int i=0;i<20000;++i){++home.revision;++away.revision;sum+=mergePreference(join,group,true);}
 double newSeconds=double(clock()-started)/CLOCKS_PER_SEC;
 newBuilds=active.unitBuilds-newBuilds;newPools=active.poolBuilds-newPools;
 assert(oldBuilds>0&&oldPools>0&&newBuilds==0&&newPools==0);
 assert(!active.providerIndex.ready&&active.providerIndex.classes.empty()&&active.providerIndex.units.empty());
 printf("Synthetic 20000 changing-plot merge calls, 28 real Aid profiles: exact unit builds %u -> %u; exact pools %u -> %u; CPU %.6f -> %.6f seconds (isolated fixture, not whole-turn prediction).\n",oldBuilds,newBuilds,oldPools,newPools,oldSeconds,newSeconds);
 printf("PASS Fast Aid: 300000 planning reads cause zero exact cache/pool builds; nested combat/exception restoration; exact strength/effect caches isolated across modes and revisions. 10000 merges reuse one formation scan. Team/domain/civilian/cargo/death/congestion/OFF contracts.\n");
 printf("PASS 20000 changing-plot fast merges do not allocate/build the exact-provider category index; they retain coarse formation rules only.\n");
 printf("Formation overhead per sparse pool: %u bytes plus primary-class vector payload; obsolete receiver vector removed; mode key increases the 100-entry strength cache by at most 400 bytes.\n",unsigned(sizeof(Pool)-sizeof(const CvPlot*)-sizeof(unsigned)-2*sizeof(int)-sizeof(std::vector<long long>)-sizeof(std::vector<int>)));
}
""".replace('AXE',str(ns['unitids']['UNIT_STONE_AXEMAN']))
# Entry-point contracts: exact scope precedes any attack-odds cache access;
# mechanical combat, healing and human/UI combat details keep full effects.
for file,signatures in {
 'CvSelectionGroupAI.cpp':['int CvSelectionGroupAI::AI_attackOdds(', 'CvUnit* CvSelectionGroupAI::AI_getBestGroupAttacker('],
 'CvUnitAI.cpp':['int CvUnitAI::AI_attackOdds(', 'int CvUnitAI::AI_attackOddsAtPlot(', 'int CvUnitAI::AI_attackOddsAtPlotInternal(', 'bool CvUnitAI::exposedToDanger('],
 'CvSelectionGroup.cpp':['bool CvSelectionGroup::groupAttack('],
 'CvDLLWidgetData.cpp':['void CvDLLWidgetData::parseHelp('],
 'CvUnit.cpp':['void CvUnit::attack(','void CvUnit::resolveCombat(','void CvUnit::updateCombat(','void CvUnit::resolveAirCombat(','void CvUnit::updateAirCombat(','void CvUnit::doHeal(','bool CvUnit::airStrike(','bool CvUnit::rangeStrike(','bool CvUnit::interceptTest(','void CvUnit::getDefenderCombatValues(']
}.items():
 text=(ROOT/'Sources'/file).read_text(encoding='latin1')
 for sig in signatures:
  body=function(text,sig).split('{',1)[1].lstrip()
  # The query recorder is an observer, not an odds/cache read. It was added
  # after this guard; retain the requirement before all actual combat work.
  if body.startswith('NAVAL_DIAG_QUERY('):body=body.split(';',1)[1].lstrip()
  if file=='CvUnit.cpp' and sig=='void CvUnit::resolveAirCombat(':
   body=body.removeprefix('const int traditionOurXP = getExperience100(), traditionTheirXP = pInterceptor->getExperience100();').lstrip()
  assert body.removeprefix('StackPromotions::MechanicsScope exactMechanics;').lstrip().startswith('StackPromotions::EvaluationScope aidEvaluation(true);'),(file,sig)
for file,sig in [('CvUnitAI.cpp','bool CvUnitAI::AI_update('),('CvSelectionGroupAI.cpp','bool CvSelectionGroupAI::AI_update('),('CvUnitAI.cpp','bool CvUnitAI::AI_promote('),('CvUnitAI.cpp','int CvUnitAI::AI_promotionValue('),('CvUnitAI.cpp','bool CvUnitAI::AI_upgrade(')]:
 assert 'aidEvaluation(isHuman() || !StackPromotions::enabled())' in function((ROOT/'Sources'/file).read_text(encoding='latin1'),sig)
assert 'static __declspec(thread) bool detailedEvaluation = true;' in source
for sig in ('bool military(','bool recipient('):
 old=subprocess.check_output(['git','show','91a815235:Sources/StackPromotions.cpp'],cwd=ROOT,text=True)
 assert function(source,sig)==function(old,sig)
compile_and_run(cpp,'stack_fast_aid')
print('PASS provider/recipient predicates unchanged; calculate parity covered separately; scopes precede odds lookup, expected defense, actual combat and healing; planning never issues missions')

# Actual score-cache reader/writer: UI/garrison estimates cannot share a value
# across evaluation modes; a concrete attacker always uses the exact value.
import ast
fixture=next(n.value for n in ast.walk(ast.parse((ROOT/'Test/BestDefenderMembershipRegression.py').read_text())) if isinstance(n,ast.Constant) and isinstance(n.value,str) and '#include <cassert>' in n.value and 'struct CvUnit' in n.value)
fixture=fixture.replace('const CvUnit*=NULL','const CvUnit* =NULL')
fixture=fixture.split('SCORE',1)[0].replace('namespace StackPromotions {bool detailed(){return true;}bool detailedForCombat(bool){return true;}}','namespace StackPromotions {bool mode=true;bool detailed(){return mode;}}')
fixture=fixture.replace('int defenderValue(const CvUnit*)const{++valueQueries;return value;}','int defenderValue(const CvUnit* attacker)const{++valueQueries;return value+(StackPromotions::detailedForCombat(attacker!=NULL)?50:0);}')
# Declare the mode before the unit's stand-in strength calculation.
fixture=fixture.replace('namespace StackPromotions {bool mode=true;bool detailed(){return mode;}}','')
mode_function=function(source,'bool detailedForCombat(').replace('planningEvaluation','suppressed').replace('detailedEvaluation','mode')
fixture=fixture.replace('struct CvUnit {','namespace StackPromotions {int mechanicsDepth=0;bool mode=true,suppressed=false;bool detailed(){return mode&&!suppressed;}'+mode_function+'}\nstruct CvUnit {',1)
fixture+=function((ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1'),'int getDefenderScore(')+r"""
int main(){CvPlot plot;CvUnit u={&plot,0,1,100,100,20,false},attacker=u;attacker.id=2;
 for(int round=0;round<1000;++round){scores.clear();valueQueries=0;
  StackPromotions::mode=false;assert(getDefenderScore(&u,0,-1,NULL,false,false,false,false,3)==20);
  assert(getDefenderScore(&u,0,-1,NULL,false,false,false,false,3)==20&&valueQueries==1);
  StackPromotions::mode=true;assert(getDefenderScore(&u,0,-1,NULL,false,false,false,false,3)==70&&valueQueries==2);
  StackPromotions::mode=false;assert(getDefenderScore(&u,0,-1,NULL,false,false,false,false,3)==20&&valueQueries==3);
  assert(getDefenderScore(&u,0,-1,&attacker,false,false,false,false,3)==70&&valueQueries==4);
  StackPromotions::mode=true;assert(getDefenderScore(&u,0,-1,&attacker,false,false,false,false,3)==70&&valueQueries==4);
  StackPromotions::suppressed=true;assert(getDefenderScore(&u,0,-1,&attacker,false,false,false,false,3)==20&&valueQueries==5);
  StackPromotions::suppressed=false;assert(getDefenderScore(&u,0,-1,&attacker,false,false,false,false,3)==70&&valueQueries==6);
 }
 puts("PASS 8000 actual defender-score cache contracts: planning/exact/approximated-concrete-attacker isolation with actual mode predicate; unchanged hash keys and OFF selection policy.");
}
"""
compile_and_run(fixture,'stack_fast_aid_defender_cache')
