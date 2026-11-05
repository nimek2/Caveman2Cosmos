"""Actual dispatch phase: reservations/partial priorities remain unchanged."""
import ast,subprocess
from NativeRegression import ROOT,function,compile_and_run
t=ast.parse((ROOT/'Test/EmptyContractMatchingRegression.py').read_text())
fixture=next(ast.literal_eval(n.value)for n in t.body if isinstance(n,ast.Assign)and any(isinstance(x,ast.Name)and x.id=='fixture'for x in n.targets)and isinstance(n.value,ast.Constant))
fixture=fixture.replace('#include <vector>','#include <vector>\n#include "ReadOnlyPathFailurePhase.h"',1)
fixture=fixture.replace('#include <vector>','#include <vector>\n#define foreach_(item,seq) for(size_t k=0;k<(seq).size();++k) for(bool once=true;once;) for(item=(seq)[k];once;once=false)',1)
fixture=fixture.replace('#include <vector>','#include <vector>\n#include "ContractTravel.h"\n#define HIGH_PRIORITY_ESCORT_PRIORITY 400',1)
fixture=fixture.replace('struct CvContractBroker {','struct CvContractBroker {\n ContractPathSearch::Budget m_contractPathBudget;void beginContractSearchTurn();\n ReadOnlyPathFailurePhase*m_pathFailurePhase;CvContractBroker():m_pathFailurePhase(NULL){}')
fixture=fixture.replace('struct CvContractBroker {','struct CvContractBroker {\n static bool isTransportCommitted(const CvUnit*){return false;}')
fixture=fixture.replace('bool before(CvUnit*', 'advertisingUnit*findBestUnit(const workRequest&r,bool same,const std::vector<int>&c,ReadOnlyPathFailures&){return findBestUnit(r,same,c);}\n bool before(CvUnit*')
fixture=fixture.replace('#include <vector>','#include <vector>\n#include <set>\n#include <climits>\n#include "DefenseDemandPerf.h"\n#define MAX_INT INT_MAX\nstruct CvPlot{};struct Global{int turn;Global():turn(0){}Global&getGame(){return *this;}int getGameTurn()const{return turn;}struct Map{CvPlot*plot(int,int){return NULL;}}map;Map&getMap(){return map;}}GC;',1)
fixture=fixture.replace('struct workRequest {','struct workRequest {bool bDefenseDemand;int iDefenseAttemptEpoch,iMaxPath,iDefenseCount;workRequest():bDefenseDemand(false),iDefenseAttemptEpoch(-1),iMaxPath(INT_MAX),iDefenseCount(0){}')
fixture=fixture.replace('struct CvContractBroker {','struct CvContractBroker {\n std::map<int,std::pair<int,int> >m_defenseReservations;bool m_defenseCandidatesReady;int m_defenseAvailabilityEpoch;std::vector<int>m_defenseCandidates;std::set<int>m_pendingDefenders;void refreshDefenderRequests(){}bool defenseNeedsDefender(const CvPlot*)const{return false;}')
fixture=fixture.replace('bool after(CvUnit*,int&,int&,CvUnit*&,bool);','bool after(CvUnit*,int&,int&,CvUnit*&,bool,bool* =NULL,int* =NULL);')
old=subprocess.check_output(['git','show','7fb941ffb:Sources/CvContractBroker.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvContractBroker.cpp').read_text(encoding='latin1')
for sig in ['void CvContractBroker::beginContractSearchTurn(', 'const workRequest* CvContractBroker::findWorkRequest(','int\tCvContractBroker::lowerPartiallyFulfilledRequestPriority(']:fixture+=function(new,sig)+'\n'
for source,label in [(old,'before'),(new,'after')]:fixture+=function(source,'bool CvContractBroker::makeContract(').replace('::makeContract','::'+label)+'\n'
main=next(ast.literal_eval(n.value)for n in t.body if isinstance(n,ast.AugAssign)and isinstance(n.value,ast.Constant))
main=main.replace('assert(newFind<oldFind&&roleReads>0);','assert(newFind==oldFind&&roleReads>0);')
compile_and_run(fixture+main,'contract_failure_phase')
