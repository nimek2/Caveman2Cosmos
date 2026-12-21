"""Compare real broker eligibility with and without the scoped property memo."""
from NativeRegression import ROOT, compile_and_run, function

unit = (ROOT / 'Sources/CvUnit.cpp').read_text(encoding='latin1')
eligibility = function(unit, 'bool CvUnit::meetsUnitSelectionCriteria(')
broker = (ROOT / 'Sources/CvContractBroker.cpp').read_text(encoding='latin1')
matching = function(broker, 'advertisingUnit* CvContractBroker::findBestUnit(')
assert matching.index('UnitTravelConnectivity::landUnitCanReach') < matching.index('meetsUnitSelectionCriteria')
assert matching.index('ContractTravel::mayArrive') < matching.index('meetsUnitSelectionCriteria')
assert 'CitySupportSearch::maySearch(routineDefense || routineProperty' in matching
posting = function(broker, 'void CvContractBroker::advertiseWork(')
start = posting.index('if (pJoinUnit == NULL && eAIType == UNITAI_PROPERTY_CONTROL')
dedup = posting[start:posting.index('\n\tif(pJoinUnit', start)]

fixture = r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include "ReadOnlyPathFailurePhase.h"
#include "CitySupportSearch.h"
enum {NO_UNITAI=-1, NO_PROPERTY=-1, NO_UNITCOMBAT=-1, UNITAI_PROPERTY_CONTROL=10};
struct CvUnitSelectionCriteria {
 int m_eUnitAI, m_eProperty, m_eHealUnitCombat;
 bool m_bNoNegativeProperties, m_bPropertyBeneficial, m_bIsHealer, m_bIsCommander, m_bIsCommodore;
 bool m_bCanCapture=false;bool matchesCapture(int)const{return true;}
};
struct City {
 int owner,id,source,decay;
 mutable int evaluations;
 bool danger;
 int getOwner() const {return owner;}
 int getID() const {return id;}
 int getTotalBuildingSourcedProperty(int p) const {return source+p;}
 int getTotalUnitSourcedProperty(int p) const {return 2*p;}
 int getPropertyNonBuildingSource(int) const {++evaluations;return 3;}
 int getPropertyDecay(int) const {return decay;}
 bool AI_isDanger() const {return danger;}
};
struct Globals{int getUnitInfo(int)const{return 0;}}GC;
struct CvUnit {
 int getUnitType()const{return 0;}bool canAttack()const{return true;}bool isOnlyDefensive()const{return false;}bool isNoCapture()const{return false;}int combatLimit()const{return 100;}
 int owner,id,role,delta;
 const City* capital;
 mutable int evaluations;
 int getOwner() const {return owner;}
 int getID() const {return id;}
 int AI_getUnitAIType() const {return role;}
 int getSameTileHeal() const {return 0;}
 int getAdjacentTileHeal() const {return 0;}
 int getBestHealingTypeConst() const {return NO_UNITCOMBAT;}
 int getNumHealSupportTotal() const {return 0;}
 bool isCommander() const {return false;}
 bool isCommodore() const {return false;}
 int AI_beneficialPropertyValueToCity(const City*,int p,ContractPropertyValues* memo=NULL) const {
  ++evaluations;
  const int key = p==NO_PROPERTY ? 0 : p;
  const ContractPropertyValues::CityBase base = memo ? memo->cityBase(*capital,key)
    : ContractPropertyValues::computeCityBase(*capital,key);
  return (100*(base.source+delta))/(base.decay+key)-(100*base.source)/base.decay;
 }
 bool meetsUnitSelectionCriteria(const CvUnitSelectionCriteria*,ContractPropertyValues*) const;
};
ELIGIBILITY
#define foreach_(decl, range) for (size_t i=0; i<(range).size(); ++i) for (bool once=true; once;) for (decl=(range)[i]; once; once=false)
struct Plot {const City* city; const City* getPlotCity() const {return city;} int getOwner() const {return city->owner;}};
struct workRequest {int iUnitId,eAIType,iAtX,iAtY,iWorkRequestId; CvUnitSelectionCriteria criteria; bool bFulfilled,bRoutineProperty;};
struct advertisingUnit {int iMatchedToRequestSeqAnyPlot;};
struct Broker {
 int m_eOwner;
 std::vector<workRequest> m_workRequests;
 std::vector<advertisingUnit> m_advertisingUnits;
 void post(int iAtX,int iAtY,int eAIType,const CvUnit* pJoinUnit,const CvUnitSelectionCriteria* criteria,const Plot* supportPlot) {
  bool routineProperty=false;
  DEDUP
  const workRequest request={pJoinUnit?pJoinUnit->id:-1,eAIType,iAtX,iAtY,(int)m_workRequests.size()+1,*criteria,false,routineProperty};
  m_workRequests.push_back(request);
 }
};
int main() {
 City first={0,17,1,5,0,false}, second={1,17,5,11,0,false};
 CvUnit oldUnits[12], newUnits[12];
 for(int i=0;i<12;++i) {
  const CvUnit u={i/6,i%6,i%3,i-6,i<6?&first:&second,0};
  oldUnits[i]=newUnits[i]=u;
 }
 ReadOnlyPathFailurePhase* slot=NULL;
 ReadOnlyPathFailurePhase phase(slot);
 int checks=0,oldBases=0,newBases=0;
 for(int i=0;i<2400;++i) {
  CvUnitSelectionCriteria criteria={i%4-1,i%5-1,NO_UNITCOMBAT,i%3==0,i%2==0,false,false,false};
  for(int j=0;j<12;++j) {
   first.evaluations=second.evaluations=0;
   const bool expected=oldUnits[j].meetsUnitSelectionCriteria(&criteria,NULL);
   oldBases+=first.evaluations+second.evaluations;
   first.evaluations=second.evaluations=0;
   assert(newUnits[j].meetsUnitSelectionCriteria(&criteria,&phase.paths()->propertyValues())==expected);
   newBases+=first.evaluations+second.evaluations;
   ++checks;
  }
 }
 int oldUnitsScored=0,newUnitsScored=0;
 for(int i=0;i<12;++i) {oldUnitsScored+=oldUnits[i].evaluations;newUnitsScored+=newUnits[i].evaluations;}
 assert(newUnitsScored*100<oldUnitsScored && newBases<=10);
 const int before=phase.paths()->propertyValues().value(newUnits[0],NO_PROPERTY);
 {
  ReadOnlyPathFailurePhase nested(slot);
  nested.beforeOrders();
  first.decay=11;
  newUnits[0].delta=18;
  assert(!phase.paths() && !nested.paths());
 }
 phase.completeCall();
 const int after=phase.paths()->propertyValues().value(newUnits[0],NO_PROPERTY);
 assert(after!=before && after==newUnits[0].AI_beneficialPropertyValueToCity(NULL,NO_PROPERTY));
 assert(CitySupportSearch::propertyHelpTurns(true,10)==3);
 assert(CitySupportSearch::propertyHelpTurns(false,10)==9);
 assert(CitySupportSearch::propertyHelpTurns(false,2)==2);
 assert(CitySupportSearch::maySearch(true,7) && !CitySupportSearch::maySearch(true,8));
 assert(CitySupportSearch::maySearch(false,8));
 Broker broker;broker.m_eOwner=0;
 Plot tile={&first};
 CvUnitSelectionCriteria criteria={NO_UNITAI,1,NO_UNITCOMBAT,false,true,false,false,false};
 broker.post(1,2,UNITAI_PROPERTY_CONTROL,NULL,&criteria,&tile);
 broker.post(1,2,UNITAI_PROPERTY_CONTROL,NULL,&criteria,&tile);
 assert(broker.m_workRequests.size()==1);
 advertisingUnit advertiser={20};broker.m_advertisingUnits.push_back(advertiser);
 first.danger=true;
 broker.post(1,2,UNITAI_PROPERTY_CONTROL,NULL,&criteria,&tile);
 assert(broker.m_workRequests.size()==1 && broker.m_advertisingUnits[0].iMatchedToRequestSeqAnyPlot==0);
 broker.m_advertisingUnits[0].iMatchedToRequestSeqAnyPlot=20;
 broker.post(1,2,UNITAI_PROPERTY_CONTROL,NULL,&criteria,&tile);
 assert(broker.m_advertisingUnits[0].iMatchedToRequestSeqAnyPlot==20);
 broker.m_workRequests[0].bFulfilled=true;
 broker.post(1,2,UNITAI_PROPERTY_CONTROL,NULL,&criteria,&tile);
 assert(broker.m_workRequests.size()==1);
 broker.post(1,3,UNITAI_PROPERTY_CONTROL,NULL,&criteria,&tile);
 criteria.m_eProperty=2;
 broker.post(1,2,UNITAI_PROPERTY_CONTROL,NULL,&criteria,&tile);
 assert(broker.m_workRequests.size()==3);
 broker.m_workRequests.clear();
 broker.post(1,2,UNITAI_PROPERTY_CONTROL,NULL,&criteria,&tile);
 assert(broker.m_workRequests.size()==1);
 printf("PASS %d equal eligibility decisions, cache invalidation and property contract rules. Unit scores %d -> %d, city baselines %d -> %d\n",
  checks,oldUnitsScored,newUnitsScored,oldBases,newBases);
}
'''
compile_and_run(fixture.replace('ELIGIBILITY', eligibility).replace('DEDUP', dedup),
                'contract_property_values')
