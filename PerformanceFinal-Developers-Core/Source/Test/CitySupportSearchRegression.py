"""Run the real city support selector with bounded routine and urgent cases."""
import ast
from NativeRegression import ROOT,function,compile_and_run
t=ast.parse((ROOT/'Test/ContractCandidateRegression.py').read_text())
p=next(ast.literal_eval(n.value)for n in t.body if isinstance(n,ast.Assign)and any(isinstance(x,ast.Name)and x.id=='prefix'for x in n.targets))
p=p[:p.index('struct CvSelectionGroup {')]
p=p.replace('#include <vector>','#include <vector>\n#include <cassert>\n#include "CitySupportSearch.h"\n#include "DefenderProximity.h"\n#include "ReadOnlyPathFailures.h"\n#define UNITAI_CITY_DEFENSE 10\n#define DOMAIN_LAND 0\n#define MOVE_NO_ENEMY_TERRITORY 4')
p=p.replace('struct CvUnitSelectionCriteria {};', '''
enum {UNITAI_PROPERTY_CONTROL=11, NO_PROPERTY=-1};
struct CvUnitSelectionCriteria {bool m_bPropertyBeneficial; int m_eProperty;
 CvUnitSelectionCriteria():m_bPropertyBeneficial(true),m_eProperty(NO_PROPERTY){}
};''')
p=p.replace('static int pathCalls;', 'static int propertyChecks; static int pathCalls;')
p=p.replace('bool meetsUnitSelectionCriteria(const CvUnitSelectionCriteria*) const {return eligible;}',
            'bool meetsUnitSelectionCriteria(const CvUnitSelectionCriteria*,ContractPropertyValues*) const {++propertyChecks;return eligible;}')
p=p.replace('struct CvPlot { int id; };',r'''
struct CvCity;
struct CvPlot{int id,land;CvCity*city;int getX()const{return id;}int getY()const{return 0;}int area()const{return land;}int getOwner()const{return 0;}CvCity*getPlotCity()const{return city;}};
struct CvCity{int owner;bool danger;int getOwner()const{return owner;}bool AI_isDanger()const{return danger;}};
struct CvUnit;
struct CvSelectionGroup{const CvUnit* head;int getID()const{return 0;}int getHeadUnitAI()const{return 0;}int getDomainType()const{return DOMAIN_LAND;}const CvUnit*getHeadUnit()const{return head;}};
namespace OffensiveStackBalance{struct Counts{int defenders;Counts():defenders(0){}template<class T>void add(const T&){} };inline bool offensive(int){return false;}inline Counts count(const CvSelectionGroup&){return Counts();}inline bool allows(const Counts&,const Counts&){return true;}}
struct RouteReachAccess{};struct CvPlayer{static bool routeReachEnabled(){return false;}const RouteReachAccess*getCachedRouteReachForDefenders()const{return NULL;}}player;
#define GET_PLAYER(x) player
inline DefenderProximity::Key defenderCityProximity(const CvPlot*p,const CvCity*,int){return DefenderProximity::Key(false,-1,0,p->id);}
inline DefenderProximity::Key defenderCityProximity(const CvPlot*p,const CvCity*c,const RouteReachAccess*,int n){return defenderCityProximity(p,c,n);}
''')
p=p.replace('int AI_getUnitAIType() const {return ai;}',r'''
int AI_getUnitAIType()const{return ai;}int getDomainType()const{return DOMAIN_LAND;}
int getID()const{return id;}int getTeam()const{return 0;}int getX()const{return position->id;}int getY()const{return 0;}
CvSelectionGroup*getGroup()const{static CvSelectionGroup group;group.head=this;return &group;}bool isHuman()const{return false;}bool canAirliftAt(const CvPlot*,int,int)const{return false;}
''')
p=p.replace('bool generatePath(CvPlot*,','bool generatePath(const CvPlot*,')
p=p.replace('*result=reachable ? turns : MAX_INT;', 'if(result)*result=reachable ? turns : MAX_INT;')
p=p.replace('struct FakeMap {',r'''
namespace UnitTravelConnectivity {inline bool landUnitCanReach(const CvUnit*u,const CvPlot*t,bool=false){return u->plot()->area()==t->area();}}
struct FakeMap {''')
p=p.replace('struct FakeGlobals {FakeMap map;', 'struct FakeGame{bool isNetworkMultiPlayer()const{return false;}};\nstruct FakeGlobals {FakeMap map;FakeGame game;FakeGame&getGame(){return game;}')
p=p.replace('const wchar_t* m_ownerName;', 'const wchar_t* m_ownerName;int m_eOwner;')
p=p.replace('public:\n std::vector<advertisingUnit>', 'public:\n ContractPathSearch::Budget m_contractPathBudget;\n static bool isTransportCommitted(const CvUnit*){return false;}\n advertisingUnit*findDemandDefender(const workRequest&,bool,ReadOnlyPathFailures&,bool){return NULL;}\n std::vector<advertisingUnit>')
p=p.replace('struct workRequest {', 'struct workRequest {bool bDefenseDemand;workRequest():bDefenseDemand(false){}')
p=p.replace('advertisingUnit* after(const workRequest&,bool,const std::vector<int>&);','advertisingUnit* after(const workRequest&,bool,const std::vector<int>&,ReadOnlyPathFailures&,bool=false);')
p=p.replace(' advertisingUnit* after(', ''' int contractArrivalEstimate(const workRequest&,const CvUnit*,const CvPlot*,int,int,ReadOnlyPathFailures&,bool);
 ContractPathSearch::Result probeContract(const workRequest&,const CvUnit*,const CvPlot*,int,int,ReadOnlyPathFailures&,bool);
 advertisingUnit* after(''')
s=(ROOT/'Sources/CvContractBroker.cpp').read_text(encoding='latin1')
key='DefenderProximity::Key(false,-1,p->id,p->id)'if 'int band, hops' in (ROOT/'Sources/DefenderProximity.h').read_text()else 'DefenderProximity::Key(false,false,p->id,p->id)'
p=p.replace('DefenderProximity::Key(false,-1,0,p->id)',key)
p+='''
#include "ReadOnlyUnitPathFilter.h"
#define HIGH_PRIORITY_ESCORT_PRIORITY 400
bool checkTime=false;
bool routineProbe=false;
namespace ContractTravel {bool mayArrive(const CvUnit*u,const CvPlot*t,int limit){return u->turns<=limit;}}
int CvContractBroker::contractArrivalEstimate(const workRequest&,const CvUnit*u,const CvPlot*t,int,int limit,ReadOnlyPathFailures&,bool){
 const int distance=abs(u->getX()-t->getX());
 return !UnitTravelConnectivity::landUnitCanReach(u,t) || (checkTime&&distance>limit) ? INT_MAX : distance;
}
ContractPathSearch::Result CvContractBroker::probeContract(const workRequest&,const CvUnit*u,const CvPlot*t,int flags,int limit,ReadOnlyPathFailures&,bool routine){
 routineProbe=routine;
 return u->generatePath(t,flags,true,0,limit) ? ContractPathSearch::REACHABLE : ContractPathSearch::NO_PATH;
}
'''
code=p+'\n'+function(s,'struct ContractCandidate')+';\n'+function(s,'advertisingUnit* CvContractBroker::findBestUnit(').replace('::findBestUnit(','::after(')+r'''
CvCity target;CvContractBroker b;workRequest request;std::vector<int> candidates;
void reset(){
 b.units.clear();b.m_advertisingUnits.clear();candidates.clear();pathCalls=candidateChecks=propertyChecks=0;checkedPaths.clear();b.m_eOwner=0;b.m_ownerName=L"";target.owner=0;target.danger=false;
 for(int i=0;i<128;++i){plots[i].id=i;plots[i].land=0;plots[i].city=i==0?&target:NULL;}
 for(int i=0;i<32;++i){CvUnit u;u.id=i;u.ai=UNITAI_CITY_DEFENSE;u.turns=2;u.eligible=true;u.reachable=false;u.position=&plots[i+1];b.units.push_back(u);
 advertisingUnit a;a.iUnitId=i;a.iDefensiveValue=100;a.iOffensiveValue=0;a.iMinPriority=0;a.iContractedWorkRequest=-1;a.iMatchedToRequestSeqThisPlot=a.iMatchedToRequestSeqAnyPlot=0;a.bIsWorker=a.bIsHealer=false;b.m_advertisingUnits.push_back(a);candidates.push_back(i);}
 request.iPriority=900;request.eUnitFlags=DEFENSIVE_UNITCAPABILITIES;request.eAIType=UNITAI_CITY_DEFENSE;request.iAtX=request.iAtY=0;request.iMaxPath=MAX_INT;request.iUnitId=-1;request.iWorkRequestId=1;request.criteria.m_eProperty=NO_PROPERTY;
}
advertisingUnit*select(){ReadOnlyPathFailures f;return b.after(request,false,candidates,f);}
int main(){
 reset();b.units[8].reachable=true;assert(select()==NULL&&pathCalls==8);for(size_t i=0;i<checkedPaths.size();++i)assert(checkedPaths[i].second<=3);
 target.danger=true;pathCalls=0;advertisingUnit*a=select();assert(a&&a->iUnitId==8&&pathCalls>8);
 reset();b.units[0].reachable=true;b.units[0].turns=4;assert(select()==NULL);target.danger=true;a=select();assert(a&&a->iUnitId==0);
 reset();target.danger=true;request.iMaxPath=1;b.units[0].reachable=true;assert(select()==NULL);
 reset();for(int i=0;i<8;++i)plots[i+1].land=1;b.units[8].reachable=true;a=select();assert(a&&a->iUnitId==8&&checkedPaths[0].first==8);
 reset();b.units[0].position=&plots[0];assert(select()&&pathCalls==0);
 reset();std::reverse(candidates.begin(),candidates.end());b.units[0].reachable=true;assert(select()->iUnitId==0&&pathCalls==1&&checkedPaths[0].first==0);
 reset();target.danger=true;request.iPriority=399;request.iMaxPath=MAX_INT;b.units[0].reachable=true;b.units[0].turns=9;
 assert(!select());assert(checkedPaths[0].second==8);
 request.iPriority=400;pathCalls=0;checkedPaths.clear();assert(select()->iUnitId==0&&checkedPaths[0].second==10);
 reset();target.danger=true;checkTime=true;b.units[0].position=&plots[60];b.units[0].reachable=true;b.units[1].reachable=true;
 assert(select()->iUnitId==1&&pathCalls==1&&checkedPaths[0].first==1);checkTime=false;
 reset();target.danger=true;b.units[0].reachable=b.units[1].reachable=true;
 b.m_advertisingUnits[1].iDefensiveValue=30000;
 assert(select()->iUnitId==0&&pathCalls==1);
 assert(CitySupportSearch::priority(true,900)==200&&CitySupportSearch::priority(false,1)==500);
 assert(CitySupportSearch::maxTurns(true,-1)==3&&CitySupportSearch::maxTurns(false,-1)==-1&&CitySupportSearch::maxTurns(true,0)==0);
 reset();request.eUnitFlags=0;request.eAIType=UNITAI_PROPERTY_CONTROL;request.criteria.m_eProperty=2;
 for(int i=0;i<32;++i) { b.units[i].ai=UNITAI_PROPERTY_CONTROL;b.units[i].turns=12; }
 b.units[0].turns=5;b.units[0].reachable=true;
 b.units[1].turns=2;b.units[1].reachable=true;plots[2].land=1;
 b.units[2].turns=3;b.units[2].reachable=true;
 assert(select()->iUnitId==2&&propertyChecks==1&&pathCalls==1&&routineProbe&&checkedPaths[0].second==3);
 target.danger=true;propertyChecks=pathCalls=0;checkedPaths.clear();
 assert(select()->iUnitId==0&&propertyChecks==2&&pathCalls==1&&!routineProbe&&checkedPaths[0].second==9);
 puts("PASS actual broker selector: routine and urgent bounds, different land, same-plot dispatch and preflight before property scoring.");
}
'''
compile_and_run(code,'city_support_search')
