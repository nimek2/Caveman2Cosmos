"""Exercise actual native cached predicates, commitment ledger and retry budget."""
import subprocess
import DefenderDemandDispatchRegression as fixture
from NativeRegression import ROOT,compile_and_run,function

# Real physical mutation hooks invalidate facts independently of the mission
# notification. The fixture must send both for a manually simulated move.
plot_source=(ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1')
for name in ('addUnit','removeUnit'):
 assert 'DefenseNeedEvents::changed();' in function(plot_source,'void CvPlot::'+name+'(')
assert 'DefenseNeedEvents::changed();' in function((ROOT/'Sources/CvSelectionGroupAI.cpp').read_text(encoding='latin1'),'void CvSelectionGroupAI::AI_noteSizeChange(')

# Use the original dispatch adapter for this cache fixture. The current broker
# candidate index and property dispatch have their own production regressions.
adapter_source = subprocess.check_output(
    ['git', 'show', '9b59aad25:Sources/CvContractBroker.cpp'], cwd=ROOT).decode('latin1')
broker_source = (ROOT/'Sources/CvContractBroker.cpp').read_text(encoding='latin1')
dispatch = fixture.actual
for signature in ('void CvContractBroker::advertiseWork(', 'bool CvContractBroker::makeContract(',
                  'const workRequest* CvContractBroker::findWorkRequest(',
                  'int\tCvContractBroker::lowerPartiallyFulfilledRequestPriority(',
                  'void CvContractBroker::internalRemoveUnit('):
 dispatch = dispatch.replace(function(broker_source, signature), function(adapter_source, signature))

prefix=fixture.prefix.replace('#define C2C_DEFENSE_NEED_CACHE 0','#define C2C_DEFENSE_NEED_CACHE 1')
prefix=prefix.replace('int getMilitaryImprovementType()const', 'int getImprovementType()const')
prefix=prefix.replace('struct CvPlot {','int nativeCounts=0,nativeStrength=0,nativeHappy=0,nativePost=0,groupEnumerations=0;\nstruct CvPlot {')
prefix=prefix.replace('const std::vector<const CvSelectionGroup*>& groups()const{return formations;}','const std::vector<const CvSelectionGroup*>& groups()const{++groupEnumerations;return formations;}')
prefix=prefix.replace('int CvPlot::plotCount(int,int,int,const void*,int owner)const{','int CvPlot::plotCount(int,int,int,const void*,int owner)const{++nativeCounts;')
prefix=prefix.replace('int CvCity::getGarrisonStrength(bool any)const{','int CvCity::getGarrisonStrength(bool any)const{++nativeStrength;')
prefix=prefix.replace('bool CvCity::AI_isAdequateHappinessMilitary(int extra)const{','bool CvCity::AI_isAdequateHappinessMilitary(int extra)const{++nativeHappy;')
prefix=prefix.replace('return p->desired;','++nativePost;return p->desired;')
body=r'''
int main(){
 reset();CvContractBroker b=broker();activeBroker=&b;int value=-99;
 DefenseNeedCache observations;
 observations.synchronize(1,100,0);assert(!observations.lookup(0,0,0,0,0,value));
 observations.remember(0,0,0,0,0,0);assert(observations.lookup(0,0,0,0,0,value)&&value==0);
 observations.synchronize(1,100,0);assert(observations.lookup(0,0,0,0,0,value));
 observations.synchronize(2,100,0);assert(!observations.lookup(0,0,0,0,0,value));
 observations.remember(0,0,0,0,0,0);observations.synchronize(2,101,0);assert(!observations.lookup(0,0,0,0,0,value));
 observations.remember(0,0,0,0,0,0);observations.synchronize(2,101,1);assert(!observations.lookup(0,0,0,0,0,value));
 // Cached zero/adequacy uses the exact native short-circuit order. A hit
 // does not rescan occupancy, garrison strength or happiness.
 assert(!b.defenseNeedsDefender(&tiles[0]));int counts=nativeCounts,strength=nativeStrength,happy=nativeHappy;
 for(int i=0;i<10000;++i)assert(!b.defenseNeedsDefender(&tiles[0]));
 assert(nativeCounts==counts&&nativeStrength==strength&&nativeHappy==happy);
 // Queue metadata alone does not change physical source facts. A new guard
 // promise still updates incoming, and cancellation subtracts it exactly once.
 counts=nativeCounts;b.noteDefenseGroupChanged(&units[0].group);assert(b.defenseStationed(&tiles[0])==2);
 assert(DefenseDemandPerf::cacheFieldsEnabled()?nativeCounts==counts:nativeCounts>counts);
 tiles[15].improvement=0;units[2].group.mission=MISSIONAI_GUARD_BONUS;units[2].group.target=&tiles[15];
 b.noteDefenseGroupChanged(&units[2].group);b.refreshDefenseCommitments();assert(b.m_defenseCommitments.incoming(3,3)==1);
 units[2].group.mission=-1;b.noteDefenseGroupChanged(&units[2].group);b.refreshDefenseCommitments();assert(b.m_defenseCommitments.incoming(3,3)==0);
 // Hypothetical unit mutations neither invalidate nor overwrite real facts.
 unsigned __int64 revision=DefenseNeedEvents::revision();
 {DefenseNeedEvents::IgnoreTemporary outer(true);DefenseNeedEvents::changed();
  {DefenseNeedEvents::IgnoreTemporary inner(true);DefenseNeedEvents::changed();}
  assert(DefenseNeedEvents::revision()==revision&&!b.defenseCacheLookup(&tiles[0],0,0,0,value));
  b.defenseCacheRemember(&tiles[0],0,0,0,999);b.noteDefenseGroupChanged(&units[0].group);
 }
 assert(!DefenseNeedEvents::suppressed()&&DefenseNeedEvents::revision()==revision&&b.defenseStationed(&tiles[0])==2);
 int scans=groupEnumerations;++GC.turn;b.refreshDefenseCommitments();assert(groupEnumerations==scans);
 // Death/departure invalidation removes a previously verified zero.
 tiles[0].occupants.clear();DefenseNeedEvents::changed();assert(b.defenseNeedsDefender(&tiles[0]));
 // Pending departures remain live arguments, not part of the cached zero.
 reset();b=broker();activeBroker=&b;DefenseNeedEvents::changed();assert(b.canReleaseDefender(&units[0]));
 b.m_pendingDefenders.insert(1);assert(!b.canReleaseDefender(&units[0]));b.m_pendingDefenders.clear();
 cities[0].happy=2;DefenseNeedEvents::changed();assert(!b.canReleaseDefender(&units[0]));
 cities[0].happy=1;cities[0].minimumStrength=40;DefenseNeedEvents::changed();assert(!b.canReleaseDefender(&units[0]));
 // The real incoming refresh counts every eligible member, updates only
 // changed groups, and removes a partial arrival/death exactly once.
 reset();b=broker();activeBroker=&b;DefenseNeedEvents::changed();tiles[15].improvement=0;tiles[15].desired=2;b.m_defenseRequirements[15]=2;
 units[2].group.mission=MISSIONAI_GUARD_BONUS;units[2].group.target=&tiles[15];units[2].group.members.push_back(&units[3]);
 b.refreshDefenseCommitments();assert(b.m_defenseCommitments.incoming(3,3)==2&&b.m_defenseCommitments.strength(3,3)==4000);
 assert(!b.defenseNeedsDefender(&tiles[15]));
 units[3].tile=&tiles[15];tiles[15].occupants.push_back(&units[3]);DefenseNeedEvents::changed();b.noteDefenseGroupChanged(&units[2].group);
 b.refreshDefenseCommitments();assert(b.m_defenseCommitments.incoming(3,3)==1&&!b.defenseNeedsDefender(&tiles[15]));
 units[2].delayed=true;b.noteDefenseGroupChanged(&units[2].group);b.refreshDefenseCommitments();
 assert(b.m_defenseCommitments.incoming(3,3)==0&&b.defenseNeedsDefender(&tiles[15]));
 // A real cancellation removes the commitment; clearing only the mission
 // queue leaves the group's authoritative mission target unchanged.
 units[2].delayed=false;units[3].tile=&tiles[7];tiles[15].occupants.clear();units[2].group.members.pop_back();DefenseNeedEvents::changed();
 units[2].group.target=&tiles[12];units[2].group.mission=MISSIONAI_GUARD_CITY;b.noteDefenseGroupChanged(&units[2].group);b.refreshDefenseCommitments();
 assert(b.m_defenseCommitments.incoming(3,3)==0&&b.m_defenseCommitments.incoming(0,3)==1);
 units[2].group.mission=NO_UNITAI;b.noteDefenseGroupChanged(&units[2].group);b.refreshDefenseCommitments();assert(b.m_defenseCommitments.incoming(0,3)==0);
 // Count, strength and happiness transfer atomically when groups split,
 // merge, arrive or reuse an old group ID. Include a 100-member formation.
 DefenseCommitments ledger;ledger.ready=true;ledger.replace(5,3,3,100,200000,100);assert(ledger.incoming(3,3)==100);
 ledger.replace(5,3,3,60,120000,60);ledger.replace(6,3,3,40,80000,40);assert(ledger.incoming(3,3)==100&&ledger.strength(3,3)==200000);
 ledger.replace(6,3,3,0);assert(ledger.incoming(3,3)==60&&ledger.happy(3,3)==60);
 ledger.replace(5,1,1,7,14000,7);assert(ledger.incoming(3,3)==0&&ledger.incoming(1,1)==7);
 ledger.reset();assert(!ledger.ready&&ledger.incoming(1,1)==0);
 // A nearby assigned garrison is already included in native city strength;
 // it remains incoming for city-center count/happiness but adds no strength.
 reset();b=broker();activeBroker=&b;DefenseNeedEvents::changed();units[2].tile=&tiles[8];
 units[2].group.mission=MISSIONAI_GUARD_CITY;units[2].group.target=&tiles[12];b.refreshDefenseCommitments();
 assert(b.m_defenseCommitments.incoming(0,3)==1&&b.m_defenseCommitments.strength(0,3)==0);
 units[2].garrison=false;b.noteDefenseGroupChanged(&units[2].group);b.refreshDefenseCommitments();
 assert(b.m_defenseCommitments.strength(0,3)==2000);
 units[2].garrison=true;DefenseNeedEvents::changed();b.refreshDefenseCommitments();assert(b.m_defenseCommitments.strength(0,3)==0);
 // One failed fort/unit state is tried once per turn, independently of new
 // advertisers. Moving, regrouping, a new turn/map or a new ID is eligible.
 reset();DefenseFortRetries retries;retries.synchronize(100,0);const int flags=MOVE_NO_ENEMY_TERRITORY|MOVE_AVOID_ENEMY_UNITS;
 assert(!retries.failed(&units[0],&tiles[15],flags,4));retries.remember(&units[0],&tiles[15],flags,4);
 assert(retries.failed(&units[0],&tiles[15],flags,4)&&!retries.failed(&units[1],&tiles[15],flags,4)&&!retries.failed(&units[0],&tiles[15],flags,5));
 units[0].tile=&tiles[1];assert(!retries.failed(&units[0],&tiles[15],flags,4));units[0].tile=&tiles[0];
 retries.synchronize(101,0);assert(!retries.failed(&units[0],&tiles[15],flags,4));
 // The actual matcher does not repeat failed old candidates when another
 // advertiser bumps availability. This spans distinct read-only path caches.
 reset();b=broker();activeBroker=&b;DefenseNeedEvents::changed();tiles[15].improvement=0;player.posts.push_back(15);b.refreshDefenderRequests();
 for(int u=0;u<4;++u)paths[u][15]=-1;ReadOnlyPathFailures first;
 assert(!b.findDemandDefender(b.m_workRequests[0],false,first));int attempts=pathCalls;
 b.noteDefenderAvailability(&units[0]);ReadOnlyPathFailures second;
 assert(!b.findDemandDefender(b.m_workRequests[0],false,second)&&pathCalls==attempts);
 // Failed count/strength dispatch restores precisely the reservation once.
 reset();b=broker();activeBroker=&b;DefenseNeedEvents::changed();tiles[15].improvement=0;tiles[15].desired=2;player.posts.push_back(15);
 int x,y,limit;bool defense;CvUnit*join=NULL;assert(b.makeContract(&units[0],x,y,join,false,&defense,&limit));
 assert(b.m_workRequests[0].iDefenseCount==0&&b.m_workRequests[0].bFulfilled);
 b.cancelDefenseAssignment(0);assert(b.m_workRequests[0].iDefenseCount==1&&!b.m_workRequests[0].bFulfilled);b.cancelDefenseAssignment(0);assert(b.m_workRequests[0].iDefenseCount==1);
 reset();b=broker();activeBroker=&b;DefenseNeedEvents::changed();player.towns.push_back(&cities[2]);
 b.advertiseWork(500,1,0,3,NULL,10,10,NULL,17,false);assert(b.makeContract(&units[0],x,y,join,false,&defense,&limit));
 assert(b.m_workRequests[0].iRequiredStrengthTimes100==0);b.cancelDefenseAssignment(0);assert(b.m_workRequests[0].iRequiredStrengthTimes100==1000&&!b.m_workRequests[0].bFulfilled);
 // All departure offsets share the same native garrison and requirement
 // inputs in field mode. The Boolean control scans once for each new offset.
 reset();b=broker();activeBroker=&b;DefenseNeedEvents::changed();int base=cities[0].getGarrisonStrength(true),required=cities[0].AI_neededDefenseStrength();
 scans=nativeStrength;for(int offset=-50;offset<=50;++offset)assert(b.defenseCityDefended(&cities[0],offset,true)==(base+offset>=required));
 assert(nativeStrength-scans==(DefenseDemandPerf::cacheFieldsEnabled()?1:101));
 units[0].bonusless=true;DefenseNeedEvents::changed();
 assert(b.defenseCityDefended(&cities[0],-25,true)==cities[0].AI_isDefended(-25,true));
 assert(b.defenseCityDefended(&cities[0],-25,false)==cities[0].AI_isDefended(-25,false));
 // Randomized exact predicate reuse, including negative pending offsets and
 // strategic fallback at a turn boundary. No invented defense arithmetic.
 unsigned random=901;for(int i=0;i<12000;++i){random=random*1664525+1013904223;int extra=-int(random%5);
  cities[0].minimumStrength=int((random>>8)%70);cities[0].happy=int((random>>16)%4);DefenseNeedEvents::changed();
  bool expected=cities[0].AI_isDefended(extra,true);assert(b.defenseCityDefended(&cities[0],extra,true)==expected&&b.defenseCityDefended(&cities[0],extra,true)==expected);
  expected=cities[0].AI_isAdequateHappinessMilitary(extra);assert(b.defenseCityHappy(&cities[0],extra)==expected&&b.defenseCityHappy(&cities[0],extra)==expected);
 }
 printf("PASS native cache: 10000 verified-zero hits without scans, invalidation, exact source predicates/pending departures, live incoming count/strength/happiness, partial arrival/death/cancellation, 100-member split/merge/ID reuse, fort retry budget, 12000 native predicate comparisons\n");
}
'''
if __name__=='__main__':
 for mode in (1,2):
  configured=prefix.replace('#define C2C_DEFENSE_NEED_CACHE 1','#define C2C_DEFENSE_NEED_CACHE '+str(mode))
  compile_and_run(configured+fixture.proximity+'\n'+dispatch+'\n'+(ROOT/'Sources/DefenderDemand.inl').read_text()+'\n'+fixture.setup+body,'defense_need_cache_'+str(mode))
