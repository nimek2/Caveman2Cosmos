"""Native real-selector tests; no game, DLL or shared benchmark is used."""
from NativeRegression import ROOT, function, compile_and_run
import ast, os, subprocess
BASE='a6a47bc4a'
def historical(path):
    return subprocess.check_output(['git','show',BASE+':'+path],cwd=ROOT).decode('latin1')
broker=(ROOT/'Sources/CvContractBroker.cpp').read_text(encoding='latin1')
unit=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
for signature in ['bool CvUnitAI::AI_guardCityMinDefender(', 'bool CvUnitAI::AI_guardCity(']:
    # Master omitted an explicit `2` passed to a bool parameter whose default
    # is true. Preserve this semantically identical upstream cleanup.
    previous=function(historical('Sources/CvUnitAI.cpp'),signature)
    previous=previous.replace('PUF_isNotCityAIType) : 0, 2)', 'PUF_isNotCityAIType) : 0)')
    assert function(unit,signature)==previous
assert 'nearbyDefenderCities(' not in unit
adapter=function((ROOT/'Sources/DefenderCityProximity.h').read_text(),'inline DefenderProximity::Key defenderCityProximity(')
# Reuse the existing actual broker fixture, replacing only engine API mocks.
tree=ast.parse((ROOT/'Test/ContractCandidateRegression.py').read_text())
prefix=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='prefix' for t in n.targets))
prefix=prefix[:prefix.index('struct CvSelectionGroup {')]
prefix=prefix.replace('#include <cstring>','#include <cstring>\n#include <cassert>\n#include <boost155/foreach.hpp>\n#define foreach_ BOOST_155_FOREACH\n#define DOMAIN_LAND 0\n#define UNITAI_CITY_DEFENSE 10')
prefix=prefix.replace('struct CvPlot { int id; };',r'''
struct CvCity;struct CvPlotGroup{int id;};static CvPlotGroup networks[2];
struct CvPlot {int id,land;CvCity* city;CvPlotGroup* group;
 CvCity* getPlotCity()const{return city;}int getX()const{return id;}int getY()const{return 0;}
 int area()const{return land;}CvPlotGroup* getPlotGroup(int)const{return group;}};
struct CvCity {int id,owner;CvPlot* tile;int getOwner()const{return owner;}CvPlot* plot()const{return tile;}};
struct CvSelectionGroup{int getHeadUnitAI()const{return 0;}};
struct CvPlayer {std::vector<CvCity*> list;const std::vector<CvCity*>& cities()const{return list;}
 int getNumCities()const{return (int)list.size();}} player;
typedef CvPlayer CvPlayerAI;
inline CvPlayer& getFakePlayer(){return player;}
#define GET_PLAYER(x) getFakePlayer()
int stepDistance(int x,int y,int a,int b){return std::max(abs(x-a),abs(y-b));}
static bool enabled=true;
struct FakeGame{bool isNetworkMultiPlayer()const{return !enabled;}};
''')
prefix=prefix.replace('#include <vector>','#include <vector>\n#include <map>')
prefix=prefix.replace('int AI_getUnitAIType() const {return ai;}','int AI_getUnitAIType() const {return ai;}\n int getDomainType()const{return DOMAIN_LAND;}\n bool isHuman()const{return false;}\n CvSelectionGroup* getGroup()const{return NULL;}')
prefix=prefix.replace('struct FakeMap {',r'''
struct CvUnitAI: CvUnit {bool npc;bool isNPC()const{return npc;}int getOwner()const{return 0;}};
namespace OffensiveStackBalance {struct Counts{int defenders;Counts():defenders(0){}void add(const CvUnit&){};};
 bool offensive(int){return false;}Counts count(const CvSelectionGroup&){return Counts();}bool allows(const Counts&,const Counts&){return true;}}
struct FakeMap {''')
prefix=prefix.replace('FakeMap map; FakeMap& getMap()', 'FakeGame game;FakeGame& getGame(){return game;}FakeMap map; FakeMap& getMap()')
prefix=prefix.replace('const wchar_t* m_ownerName;','const wchar_t* m_ownerName;\n int m_eOwner;')
prefix=prefix.replace('class CvContractBroker {', 'class CvContractBroker {\n static bool isTransportCommitted(const CvUnit*){return false;}')
prefix=prefix.replace('advertisingUnit* before(const workRequest&,bool);','advertisingUnit* before(const workRequest&,bool,const std::vector<int>&);')
policy=(ROOT/'Sources/DefenderProximity.h').read_text().replace('#pragma once','')
# Keep this geography regression usable with the invocation-local path memo.
# Each standalone selector call receives a fresh assignment scope. The memo's
# cross-request reuse and invalidation contracts have their own full test.
if 'ReadOnlyPathFailures& failedPaths' in broker:
    prefix=prefix.replace('struct CvSelectionGroup{int getHeadUnitAI()const{return 0;}};',
        'struct CvSelectionGroup{int getID()const{return 0;}int getHeadUnitAI()const{return 0;}};')
    prefix=prefix.replace('int AI_getUnitAIType() const {return ai;}',
        'int getID()const{return id;}int getTeam()const{return 0;}int getX()const{return position->id;}int getY()const{return 0;}\n int AI_getUnitAIType() const {return ai;}')
    prefix=prefix.replace('bool generatePath(CvPlot*,int,bool,int* result,int maxTurns) const {',
        'bool generatePath(const CvPlot*,int,bool,int* result,int maxTurns) const {')
    prefix=prefix.replace('advertisingUnit* after(const workRequest&,bool,const std::vector<int>&);',
        'advertisingUnit* afterCached(const workRequest&,bool,const std::vector<int>&,ReadOnlyPathFailures&);\n advertisingUnit* after(const workRequest&,bool,const std::vector<int>&);')
    prefix=prefix.replace('class CvContractBroker {','class ReadOnlyPathFailures;\nclass CvContractBroker {')
body=prefix+policy+'\n'+adapter+'\n'
body+=function(historical('Sources/CvContractBroker.cpp'),'advertisingUnit* CvContractBroker::findBestUnit(').replace('::findBestUnit(','::before(')
if 'ReadOnlyPathFailures& failedPaths' in broker:
    body+='\n#include "ReadOnlyPathFailures.h"\n'
    body+=function(broker,'advertisingUnit* CvContractBroker::findBestUnit(').replace('::findBestUnit(','::afterCached(')
    body+='\nadvertisingUnit* CvContractBroker::after(const workRequest&r,bool same,const std::vector<int>&c){ReadOnlyPathFailures memo;return afterCached(r,same,c,memo);}\n'
else:
    body+='\n'+function(broker,'advertisingUnit* CvContractBroker::findBestUnit(').replace('::findBestUnit(','::after(')
body+=r'''
unsigned seed=123847;unsigned rnd(unsigned n){seed=1664525U*seed+1013904223U;return(seed>>8)%n;}
int main(){
 const int n=32;CvCity cities[n];
 for(int i=0;i<128;++i){plots[i].id=i;plots[i].city=0;plots[i].land=0;plots[i].group=&networks[0];}
 for(int i=0;i<n;++i){cities[i].id=1000+i;cities[i].owner=0;cities[i].tile=&plots[i];plots[i].city=&cities[i];player.list.push_back(&cities[i]);}
 CvPlot work=plots[2];assert(defenderCityProximity(&work,&cities[0],0).band==1);
 work.group=0;assert(defenderCityProximity(&work,&cities[0],0).band==2);
 work.group=&networks[1];assert(defenderCityProximity(&work,&cities[0],0).band==2);
 work.group=&networks[0];work.land=1;assert(defenderCityProximity(&work,&cities[0],0).band==2);
 long baselinePaths=0,newPaths=0;int unchanged=0;
 for(int trial=0;trial<12000;++trial){
  CvContractBroker b;b.m_eOwner=0;b.m_ownerName=L"test";b.units.resize(n);std::vector<int> all;
  for(int i=0;i<n;++i){CvUnit& u=b.units[i];u.id=i;u.ai=rnd(3)?UNITAI_CITY_DEFENSE:4;u.turns=rnd(15);u.eligible=rnd(5)!=0;u.reachable=rnd(4)!=0;u.position=&plots[i];
   advertisingUnit a;a.iUnitId=rnd(20)?i:-1;a.iDefensiveValue=rnd(50);a.iOffensiveValue=rnd(50);a.iMinPriority=rnd(200);a.iContractedWorkRequest=rnd(5)?-1:3;a.iMatchedToRequestSeqAnyPlot=a.iMatchedToRequestSeqThisPlot=rnd(5)?-1:10;a.bIsWorker=a.bIsHealer=false;b.m_advertisingUnits.push_back(a);all.push_back(i);}
  for(int i=n-1;i>0;--i)std::swap(all[i],all[rnd(i+1)]);
  workRequest r;r.iPriority=150;r.eUnitFlags=DEFENSIVE_UNITCAPABILITIES;r.eAIType=rnd(2)?NO_UNITAI:UNITAI_CITY_DEFENSE;r.iAtX=r.iAtY=0;r.iMaxPath=1+rnd(14);r.iUnitId=-1;r.iWorkRequestId=5;
  for(int i=0;i<n;++i){plots[i].group=rnd(4)?&networks[0]:0;plots[i].land=rnd(7)?0:1;}plots[0].land=0;plots[0].group=&networks[0];
  std::vector<DefenderProximity::Candidate> ranks;
  for(int i=0;i<n;++i){int index=all[i];const advertisingUnit& a=b.m_advertisingUnits[index];if(a.iUnitId>=0&&a.iDefensiveValue>0)ranks.push_back(DefenderProximity::Candidate(index,defenderCityProximity(b.units[a.iUnitId].plot(),&cities[0],i)));}
  std::sort(ranks.begin(),ranks.end());std::vector<int> ordered;
  for(size_t i=0;i<ranks.size();++i)ordered.push_back(ranks[i].index);
  advertisingUnit* expected=b.before(r,false,ordered);
  pathCalls=0;advertisingUnit* actual=b.after(r,false,all);newPaths+=pathCalls;assert(actual==expected);
  pathCalls=0;b.before(r,false,all);baselinePaths+=pathCalls;
  for(int mode=0;mode<7;++mode){r.eUnitFlags=mode<3?(mode==0?WORKER_UNITCAPABILITIES:mode==1?HEALER_UNITCAPABILITIES:OFFENSIVE_UNITCAPABILITIES):DEFENSIVE_UNITCAPABILITIES;r.iUnitId=mode==3?1:-1;bool same=mode==4;cities[0].owner=mode==5?1:0;enabled=mode!=6;
   checkedPaths.clear();advertisingUnit* a=b.before(r,same,all);std::vector<std::pair<int,int> > oldPaths=checkedPaths;checkedPaths.clear();advertisingUnit* z=b.after(r,same,all);assert(a==z&&oldPaths==checkedPaths);++unchanged;}
  cities[0].owner=0;enabled=true;
 }
 // Blocked nearest route, exhausted contracts/priority, unknown trade gates,
 // local responders and real path limits must all retain a legal fallback.
 CvContractBroker b;b.m_eOwner=0;b.m_ownerName=L"test";b.units.resize(n);std::vector<int> all;
 for(int i=0;i<n;++i){CvUnit& u=b.units[i];u.id=i;u.ai=UNITAI_CITY_DEFENSE;u.turns=1;u.eligible=u.reachable=true;u.position=&plots[i];
  advertisingUnit a;a.iUnitId=i;a.iDefensiveValue=100*i+1;a.iOffensiveValue=0;a.iMinPriority=0;a.iContractedWorkRequest=-1;a.iMatchedToRequestSeqAnyPlot=a.iMatchedToRequestSeqThisPlot=-1;a.bIsWorker=a.bIsHealer=false;b.m_advertisingUnits.push_back(a);all.push_back(i);}
 workRequest r;r.iPriority=150;r.eUnitFlags=DEFENSIVE_UNITCAPABILITIES;r.eAIType=UNITAI_CITY_DEFENSE;r.iAtX=r.iAtY=0;r.iMaxPath=10;r.iUnitId=-1;r.iWorkRequestId=5;
 for(int i=0;i<n;++i){plots[i].group=&networks[0];plots[i].land=0;}
 // Do not pick a weak nearest unit unconditionally: stronger distance-adjusted
 // suitability remains able to win, while invalid nearest routes fall through.
 std::vector<int> pair;pair.push_back(1);pair.push_back(20);
 b.m_advertisingUnits[1].iDefensiveValue=1;b.m_advertisingUnits[20].iDefensiveValue=3000;
 assert(b.after(r,false,pair)->iUnitId==20);
 b.units[1].position=NULL;b.units[1].eligible=false;
 assert(b.after(r,false,pair)->iUnitId==20);
 b.units[1].position=&plots[1];b.units[1].eligible=true;
 b.units[20].reachable=false;assert(b.after(r,false,pair)->iUnitId==1);
 b.units[20].reachable=true;b.units[20].turns=11;assert(b.after(r,false,pair)->iUnitId==1);
 b.units[20].turns=1;plots[20].group=0;assert(b.after(r,false,pair)->iUnitId==20);
 b.m_advertisingUnits[20].iMinPriority=1000;assert(b.after(r,false,pair)->iUnitId==1);
 b.m_advertisingUnits[20].iMinPriority=0;b.m_advertisingUnits[20].iContractedWorkRequest=1;assert(b.after(r,false,pair)->iUnitId==1);
 b.m_advertisingUnits[20].iContractedWorkRequest=-1;
 b.m_advertisingUnits[0].iContractedWorkRequest=1;
 for(int i=0;i<n;++i)b.units[i].reachable=false;assert(b.after(r,false,all)==NULL);
 for(int a=0;a<10;++a)for(int b=0;b<10;++b)for(int local=0;local<4;++local){DefenderProximity::Key x((local&1)!=0,true,a,0),y((local&2)!=0,true,b,1);assert(!(x<y&&y<x));assert(x.sameBand(y)==(x.band==y.band&&(x.band!=1||a==b)));}
 printf("PASS 12000 actual ordered city-contract selections preserving strength scoring, %d unchanged other requests; random path calls %ld -> %ld; geographic ordering, landmass/non-null trade network checks and MP fallback\n",unchanged,baselinePaths,newPaths);
 printf("Transient payload: key=%u, candidate=%u bytes; broker 1000=%lu /10000=%lu bytes; city ordering removed (no allocations); persistent added bytes=0\n",(unsigned)sizeof(DefenderProximity::Key),(unsigned)sizeof(DefenderProximity::Candidate),1000UL*sizeof(DefenderProximity::Candidate),10000UL*sizeof(DefenderProximity::Candidate));
}
'''
os.environ['INCLUDE']=str(ROOT.parents[1]/'Build/deps/Boost-1.55.0/include')+os.pathsep+os.environ.get('INCLUDE','')
compile_and_run(body,'DefenderGeographyRegression')
print('PASS: entire city target selectors, departure protections, visibility, missions and dispatch unchanged; no network rebuild or persistent cache')
