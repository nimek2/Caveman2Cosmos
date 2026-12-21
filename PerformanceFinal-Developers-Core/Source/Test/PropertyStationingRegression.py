"""Run the real local investigator/infiltrator predicates with controlled state."""
from PerformancePortTestSupport import ROOT, function, compile_and_run

source = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
# Forward declarations precede the definitions; extract the latter.
body = source[source.index('void addPropertyControlSources('):]
fixture = r'''
#include <vector>
#include <map>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstddef>
typedef int PropertyTypes; typedef int PromotionTypes; typedef int TeamTypes;
enum { PROPERTYSOURCE_CONSTANT, GAMEOBJECT_CITY, GAMEOBJECT_PLOT, NO_TEAM=-1,
 MAX_PC_PLAYERS=40, MISSIONAI_INVESTIGATOR_MAINTAIN=7 };
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
struct CvGameObject {};
struct CvPropertySource {int property,type,object,amount;
 int getProperty()const{return property;} int getType()const{return type;}
 int getObjectType()const{return object;}};
struct CvPropertySourceConstant: CvPropertySource {int getAmountPerTurn(const CvGameObject*)const{return amount;}};
struct CvPropertyManipulators {std::vector<const CvPropertySource*> sources;
 const std::vector<const CvPropertySource*>& getSources()const{return sources;}};
struct Info {CvPropertyManipulators effects;const CvPropertyManipulators* getPropertyManipulators()const{return &effects;}};
typedef Info CvPromotionInfo;
struct PromotionKeyedInfo {bool m_bHasPromotion;};
struct Property {int weight;int getAIWeight()const{return weight;}};
struct Globals {std::vector<Property> properties;Info promotions[3];
 int getNumPropertyInfos()const{return properties.size();}
 const Property& getPropertyInfo(int p)const{return properties[p];}
 const Info& getPromotionInfo(int p)const{return promotions[p];}} GC;
struct CvCity {int owner;int getOwner()const{return owner;}};
struct CvPlot {CvCity* city;int team;CvCity* getPlotCity()const{return city;}int getTeam()const{return team;}};
struct Group {bool hidden;int mission;bool isInvisible(int)const{return hidden;}
 int AI_getMissionAIType()const{return mission;}};
struct Player {int maintainers;int AI_plotTargetMissionAIs(const CvPlot*,int,const void*,int)const{return maintainers;}} player;
struct Team {int attitude;int AI_getAttitudeWeight(int)const{return attitude;}} team;
#define GET_PLAYER(x) player
#define GET_TEAM(x) team
struct CvUnitAI {CvPlot tile;Group group;Info info;CvGameObject object;
 bool buildup,wanted;int owner,ownTeam;std::map<int,PromotionKeyedInfo> promotions;
 const CvPlot* plot()const{return &tile;}const Group* getGroup()const{return &group;}
 bool isBuildUp()const{return buildup;}bool isWanted()const{return wanted;}
 int getOwner()const{return owner;}int getTeam()const{return ownTeam;}
 const Info& getUnitInfo()const{return info;}const CvGameObject* getGameObject()const{return &object;}
 const std::map<int,PromotionKeyedInfo>& getPromotionKeyedInfo()const{return promotions;}};
'''
fixture += function(body, 'void addPropertyControlSources(')
fixture += function(body, 'bool investigatorNeededLocally(')
fixture += function(body, 'bool infiltratorWorkingLocally(')
fixture += r'''
int main(){
 CvCity city;city.owner=0;CvUnitAI unit;unit.owner=0;unit.ownTeam=0;unit.tile.city=&city;
 long cases=0;
 for(int owner=0;owner<2;++owner)for(int mission=0;mission<2;++mission)for(int n=0;n<8;++n){
  city.owner=owner;unit.group.mission=mission?MISSIONAI_INVESTIGATOR_MAINTAIN:0;player.maintainers=n;
  assert(investigatorNeededLocally(&unit)==(owner==0 && n<1+mission));++cases;
 }
 unit.tile.city=NULL;assert(!investigatorNeededLocally(&unit));unit.tile.city=&city;
 GC.properties.resize(101);unit.tile.team=1;unit.buildup=true;unit.wanted=false;
 unit.group.hidden=true;team.attitude=-50;
 CvPropertySourceConstant base,promoted;
 base.type=promoted.type=PROPERTYSOURCE_CONSTANT;base.object=promoted.object=GAMEOBJECT_CITY;
 unit.info.effects.sources.push_back(&base);GC.promotions[0].effects.sources.push_back(&promoted);
 for(int p=0;p<101;++p)for(int sign=-1;sign<=1;++sign)for(int amount=-3;amount<=3;++amount)
 for(int bonus=-3;bonus<=3;++bonus)for(int active=0;active<2;++active){
  for(int j=0;j<101;++j)GC.properties[j].weight=0;
  GC.properties[p].weight=sign*100;base.property=promoted.property=p;
  base.amount=amount;promoted.amount=bonus;unit.promotions[0].m_bHasPromotion=active!=0;
  assert(infiltratorWorkingLocally(&unit)==((amount+(active?bonus:0))*sign<0));++cases;
 }
 // A harmful effect supplied only by an active promotion is included.
 base.amount=0;promoted.amount=4;GC.properties[100].weight=-100;unit.promotions[0].m_bHasPromotion=true;
 assert(infiltratorWorkingLocally(&unit));
 unit.buildup=false;assert(!infiltratorWorkingLocally(&unit));unit.buildup=true;
 unit.wanted=true;assert(!infiltratorWorkingLocally(&unit));unit.wanted=false;
 unit.group.hidden=false;assert(!infiltratorWorkingLocally(&unit));unit.group.hidden=true;
 unit.tile.city=NULL;assert(!infiltratorWorkingLocally(&unit));unit.tile.city=&city;
 unit.tile.team=0;assert(!infiltratorWorkingLocally(&unit));unit.tile.team=NO_TEAM;
 assert(!infiltratorWorkingLocally(&unit));unit.tile.team=MAX_PC_PLAYERS;
 assert(!infiltratorWorkingLocally(&unit));unit.tile.team=1;
 team.attitude=0;assert(!infiltratorWorkingLocally(&unit));team.attitude=-50;
 promoted.object=GAMEOBJECT_PLOT;assert(!infiltratorWorkingLocally(&unit));promoted.object=GAMEOBJECT_CITY;
 promoted.type=9;assert(!infiltratorWorkingLocally(&unit));promoted.type=PROPERTYSOURCE_CONSTANT;
 assert(infiltratorWorkingLocally(&unit));
 printf("PASS %ld actual stationing predicates: own/foreign city, mission counts, 101 property IDs, net base/promotion effects, inactive promotions, BuildUp, wanted, visibility, diplomacy and source type\n",cases);
}
'''

if __name__ == '__main__':
    investigator = function(source, 'void CvUnitAI::AI_InvestigatorMove(')
    assert investigator.index('exposedToDanger(') < investigator.index('AI_heal(') < investigator.index('AI_arrest(') < investigator.index('investigatorNeededLocally(') < investigator.index('AI_travelToUpgradeCity(') < investigator.index('processContracts(')
    fulfillment = function(source, 'bool CvUnitAI::AI_InvestigatorFulfillment(')
    assert fulfillment.index('investigatorNeededLocally(') < fulfillment.index('player.cities()')
    infiltrator = function(source, 'void CvUnitAI::AI_InfiltratorMove(')
    for gate in ['!workingLocally && getGroup()->getNumUnits()', '!workingLocally && !isWanted()', '!workingLocally && getGroup()->isInvisible']:
        assert gate in infiltrator
    assert 'if (isWanted() && getGroup()->getNumUnits() == 1)' in infiltrator
    assert 'pushMissionInternal(MISSION_SABOTAGE)' in infiltrator
    assert 'MISSIONAI_INFILTRATOR_MAINTAIN' in infiltrator
    compile_and_run(fixture, 'property_stationing')
