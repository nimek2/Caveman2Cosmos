"""Native broker range and budget checks with a deterministic map and path probe."""
import ast
from NativeRegression import ROOT, function, compile_and_run

tender_fixture = ast.parse((ROOT/'Test/TenderLandHopsRegression.py').read_text())
fixture = next(ast.literal_eval(n.value) for n in tender_fixture.body
               if isinstance(n, ast.Assign) and any(
                   isinstance(x, ast.Name) and x.id == 'fixture' for x in n.targets))
fixture = fixture.split('struct Order', 1)[0]
fixture = fixture.replace('bool isOpenBorders(int)const{return false;}',
                          'bool isOpenBorders(int)const{return true;}')
fixture = fixture.replace('struct CvGame{', 'struct CvGame{int turn;int getGameTurn()const{return turn;}')
fixture = fixture.replace('struct CvMap {', 'struct CvMap {int getType()const{return 0;}')
fixture = fixture.replace('int plotNum(int x,int){', 'int plotNum(int x,int)const{')
source = (ROOT/'Sources/CvContractBroker.cpp').read_text(encoding='latin1')
path_source = (ROOT/'Sources/CvPathGenerator.cpp').read_text(encoding='latin1')
fixture += r'''
#include "ReadOnlyPathFailures.h"
#include "ContractPathSearch.h"
#define MOVE_SAFE_TERRITORY 2
#define HIGH_PRIORITY_ESCORT_PRIORITY 400
#define foreach_(decl,range) for(size_t i=0;i<(range).size();++i) for(bool once=true;once;) for(decl=(range)[i];once;once=false)
bool atWar(int a,int b){return a!=b&&(a==1||b==1);}
struct CvUnit;
struct CvSelectionGroup{
 const CvPlot* tile;
 int id,remaining,base;
 std::vector<const CvUnit*> members;
 const CvPlot* plot()const{return tile;}
 int getID()const{return id;}
 int getX()const{return tile->x;}
 int getY()const{return 0;}
 int baseMoves()const{return base;}
 int movesLeft()const{return remaining;}
 int getDomainType()const{return DOMAIN_LAND;}
 int getHeadTeam()const{return 0;}
 const CvUnit* getHeadUnit()const{return members[0];}
 const std::vector<const CvUnit*>& units()const{return members;}
 static struct CvPathGenerator* getPathGenerator();
};
struct CvUnit{
 CvSelectionGroup* group;
 int movement;
 CvSelectionGroup* getGroup()const{return group;}
 int maxMoves()const{return movement;}
 bool atPlot(const CvPlot* p)const{return group->tile==p;}
};
namespace UnitTravelConnectivity{
 bool landUnitCanReach(const CvUnit* u,const CvPlot* p){return u->group->tile->region==p->region;}
}
struct CvPathGenerator{
 int calls,used,resets,m_nodesProcessed;
 bool reachable;
 bool generatePathInternal(const CvPlot*,const CvPlot*,CvSelectionGroup*,int,int,int,int limit){
  ++calls; m_nodesProcessed+=std::min(used,limit);return reachable&&used<=limit;
 }
 void reset(){++resets;}
 bool probeContractPath(const CvPlot*,const CvPlot*,CvSelectionGroup*,int,int,int,int&);
} generator;
CvPathGenerator* CvSelectionGroup::getPathGenerator(){return &generator;}
struct workRequest{int iPriority,iWorkRequestId;bool bFulfilled;};
struct advertisingUnit{int iMatchedToRequestSeqAnyPlot;};
struct CvContractBroker{
 ContractPathSearch::Budget m_contractPathBudget;
 std::vector<workRequest> m_workRequests;
 std::vector<advertisingUnit> m_advertisingUnits;
 int contractArrivalEstimate(const workRequest&,const CvUnit*,const CvPlot*,int,int,ReadOnlyPathFailures&,bool=false);
 ContractPathSearch::Result probeContract(const workRequest&,const CvUnit*,const CvPlot*,int,int,ReadOnlyPathFailures&,bool=false);
 void beginContractSearchTurn();
};
'''
fixture += function(path_source, 'bool CvPathGenerator::probeContractPath(')
geometry = (ROOT/'Sources/TenderRoadGeometry.h').read_text(encoding='latin1')
fixture += function(geometry, 'class TenderRoadGeometry') + ';\n'
fixture += '\n'.join(function(source, signature)+';' for signature in
                     ['class ContractRoadGeometry', 'struct ContractProbe'])
fixture += '\n'.join(function(source, signature) for signature in
                     ['int CvContractBroker::contractArrivalEstimate(', 'ContractPathSearch::Result CvContractBroker::probeContract(',
                      'void CvContractBroker::beginContractSearchTurn('])
fixture += r'''
void testRange(){
 for(int i=0;i<64;++i){
  CvPlot tile={i,NO_ROUTE,0,0,false,false,true,NULL};GC.map.plots[i]=tile;
 }
 CvContractBroker broker;broker.beginContractSearchTurn();
 CvSelectionGroup group;group.tile=&GC.map.plots[10];group.id=3;group.remaining=60;group.base=1;
 CvUnit unit={&group,60};group.members.push_back(&unit);
 workRequest request={100,1,false};
 CvPlot* target=&GC.map.plots[0];
 ReadOnlyPathFailures paths;
 GC.map.plots[40].route=0;
 assert(broker.contractArrivalEstimate(request,&unit,target,MOVE_SAFE_TERRITORY,2,paths)==INT_MAX);
 // Same endpoints now connected by real roads. An isolated road elsewhere
 // never supplies that speed to the fields between origin and destination.
 for(int i=0;i<=10;++i)GC.map.plots[i].route=0;
 paths.clear();
 assert(broker.contractArrivalEstimate(request,&unit,target,MOVE_SAFE_TERRITORY,2,paths)<INT_MAX);
 const int accesses=GC.map.accesses;
 assert(broker.contractArrivalEstimate(request,&unit,target,MOVE_SAFE_TERRITORY,2,paths)<INT_MAX);
 assert(accesses==GC.map.accesses);
 GC.map.plots[5].owner=1;paths.clear();
 assert(broker.contractArrivalEstimate(request,&unit,target,MOVE_SAFE_TERRITORY,2,paths)==INT_MAX);
 assert(broker.contractArrivalEstimate(request,&unit,target,MOVE_NO_ENEMY_TERRITORY,2,paths)==INT_MAX);
 GC.map.plots[5].owner=2;paths.clear();
 assert(broker.contractArrivalEstimate(request,&unit,target,MOVE_SAFE_TERRITORY,2,paths)==INT_MAX);
 assert(broker.contractArrivalEstimate(request,&unit,target,MOVE_NO_ENEMY_TERRITORY,2,paths)<INT_MAX);
 GC.map.plots[10].region=1;
 assert(broker.contractArrivalEstimate(request,&unit,target,MOVE_NO_ENEMY_TERRITORY,2,paths)==INT_MAX);
}

void testProbe(){
 using namespace ContractPathSearch;
 CvContractBroker broker;broker.beginContractSearchTurn();
 CvSelectionGroup group;group.tile=&GC.map.plots[10];group.id=3;
 CvUnit first={&group,60}, second={&group,60};
 ReadOnlyPathFailures paths;
 CvPlot* target=&GC.map.plots[0];
 workRequest request={100,1,false};
 generator.calls=generator.resets=generator.m_nodesProcessed=0;
 generator.used=50;generator.reachable=true;
 assert(broker.probeContract(request,&first,target,2,8,paths)==REACHABLE);
 assert(broker.probeContract(request,&second,target,2,8,paths)==REACHABLE);
 assert(generator.calls==1);
 paths.clear();
 assert(broker.probeContract(request,&second,target,2,8,paths)==REACHABLE&&generator.calls==2);
 generator.used=2000;
 assert(broker.probeContract(request,&second,target,2,5,paths)==DEFERRED);
 assert(broker.probeContract(request,&first,target,2,5,paths)==DEFERRED&&generator.calls==3);
 assert(generator.resets==1);
 workRequest urgent={500,2,false};
 assert(broker.probeContract(urgent,&first,target,2,5,paths)==REACHABLE&&generator.calls==4);
 assert(broker.probeContract(request,&first,target,2,5,paths)==REACHABLE&&generator.calls==4);
 // Deferred requests reopen next turn, preserving earlier sequence stamps.
 broker.m_workRequests.push_back(request);
 advertisingUnit waiting={7};broker.m_advertisingUnits.push_back(waiting);
 broker.beginContractSearchTurn();
 assert(broker.m_advertisingUnits[0].iMatchedToRequestSeqAnyPlot==7);
 ++GC.game.turn;broker.beginContractSearchTurn();
 assert(broker.m_advertisingUnits[0].iMatchedToRequestSeqAnyPlot==7);
 assert(broker.m_contractPathBudget.retryPending(1) && !broker.m_contractPathBudget.retryPending(2));
 broker.m_contractPathBudget.completeRetryPass();
 assert(!broker.m_contractPathBudget.retryPending(1) && broker.m_contractPathBudget.retry(1));
 paths.clear();
 assert(broker.probeContract(request,&first,target,2,5,paths)==REACHABLE);

 paths.clear();
 while(broker.m_contractPathBudget.allowance(false))
  broker.m_contractPathBudget.spend(broker.m_contractPathBudget.allowance(false));
 const int beforeReserve=generator.calls;
 assert(broker.probeContract(urgent,&first,target,2,5,paths,true)==DEFERRED);
 assert(generator.calls==beforeReserve);
 assert(broker.probeContract(urgent,&first,target,2,5,paths)==REACHABLE);
 assert(generator.calls==beforeReserve+1);

 Budget budget;budget.beginTurn(1);
 int normal=0, reserve=0;
 while(budget.allowance(false)){
  const int spent=budget.allowance(false);normal+=spent;budget.spend(spent);
 }
 while(budget.allowance(true)){
  const int spent=budget.allowance(true);reserve+=spent;budget.spend(spent);
 }
 assert(normal==16000&&reserve==8000);
 assert(!budget.beginTurn(1)&&!budget.allowance(true));
 assert(budget.beginTurn(2)&&budget.allowance(true)==4096);
 for(int i=0;i<48;++i)assert(budget.takeField(false));
 assert(!budget.takeField(false));
 for(int i=0;i<16;++i)assert(budget.takeField(true));
 assert(!budget.takeField(true));
}
int main(){
 GC.game.turn=100;testRange();testProbe();
 puts("PASS actual broker estimates, local roads, hostile and neutral borders, shared group probes, deferred retries and urgent reserves.");
}
'''
compile_and_run(fixture, 'broker_range')
