"""Native execution of the actual experimental city dispatcher and source reader."""
import re
import os
from NativeRegression import ROOT, function, compile_and_run

cpp = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')

def loops(text):
    counter = [0]
    def replace(m):
        counter[0] += 1
        typ, name, collection = m.groups()
        index = 'loop%d' % counter[0]
        return 'for(size_t %s=0;%s<(%s).size();++%s){%s %s=(%s)[%s];' % (index,index,collection,index,typ,name,collection,index)
    return re.sub(r'foreach_\(((?:const )?.+?) (\w+), (.+)\)\s*\{', replace, text)

fixture = r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <map>
#include <string>
#include <algorithm>
#include "CityPropertyDispatch.h"
#define PROFILE_FUNC()
typedef int PropertyTypes;typedef int PromotionTypes;typedef int PromotionLineTypes;typedef int MissionAITypes;typedef int UnitTypes;
enum {GAMEOBJECT_CITY=1,GAMEOBJECT_PLOT=2,PROPERTYSOURCE_CONSTANT=3,RELATION_SAME_PLOT=4,NO_PROMOTIONLINE=-1,
 DOMAIN_LAND=0,UNITAI_PROPERTY_CONTROL=10,NO_UNIT=-1,NO_MISSIONAI=-1,MISSIONAI_PROPERTY_CONTROL_RESPONSE=11,
 MISSIONAI_PROPERTY_CONTROL_MAINTAIN=12,MISSIONAI_WAIT_FOR_ESCORT=13,MISSIONAI_CONTRACT=14,MISSION_MOVE_TO=20,MISSION_SKIP=21,
 MOVE_WITH_CAUTION=32,CONTRACTUAL_STATE_FOUND_WORK=1,CONTRACTUAL_STATE_AWAITING_ANSWER=2};
struct CvGameObject{int type;CvGameObject(int t=GAMEOBJECT_CITY):type(t){}};
struct IntExpr{virtual ~IntExpr(){}};struct IntExprConstant:IntExpr{};struct IntExprVariable:IntExpr{};
struct CvPropertySource {int property,object,type,relation;bool active;virtual ~CvPropertySource(){}
 int getProperty()const{return property;}int getObjectType()const{return object;}int getType()const{return type;}
 int getRelation()const{return relation;}bool isActive(const CvGameObject*)const{return active;}};
struct CvPropertySourceConstant:CvPropertySource {int amount;IntExpr* expr;
 int getAmountPerTurn(const CvGameObject*)const{return amount;}const IntExpr* getAmountPerTurnExpr()const{return expr;}};
struct CvPropertyManipulators {std::vector<CvPropertySource*> sources;int interactions,propagators;
 CvPropertyManipulators():interactions(0),propagators(0){}int getNumInteractions()const{return interactions;}
 int getNumPropagators()const{return propagators;}const std::vector<CvPropertySource*>& getSources()const{return sources;}};
struct Info {CvPropertyManipulators mani;int line;Info():line(-1){}
 const CvPropertyManipulators* getPropertyManipulators()const{return &mani;}int getPromotionLine()const{return line;}};
typedef Info CvPromotionInfo;typedef std::string CvString;
struct PromotionKeyedInfo{bool m_bHasPromotion;};
struct CvPropertyInfo{int weight,target;std::string name;int getAIWeight()const{return weight;}bool isTargetLevelbyEraType(int)const{return false;}
 int getTargetLevelbyEraType(int)const{return target;}int getTargetLevel()const{return target;}const char* getType()const{return name.c_str();}};
struct Line{bool buildup;bool isBuildUp()const{return buildup;}};
struct Game{int turn;int getGameTurn()const{return turn;}};
struct Globals{std::vector<CvPropertyInfo> properties;std::vector<Info> infos,promos;std::vector<Line> lines;Game game;int minimum;
 int getNumPropertyInfos()const{return properties.size();}const CvPropertyInfo& getPropertyInfo(int p)const{return properties[p];}
 const Info& getUnitInfo(int p)const{return infos[p];}const Info& getPromotionInfo(int p)const{return promos[p];}
 const Line& getPromotionLineInfo(int p)const{return lines[p];}int getC2C_MIN_PROP_CONTROL()const{return minimum;}Game& getGame(){return game;}}GC;
struct CvCity;struct CvUnitAI;struct CvSelectionGroup;struct CvPlayerAI;
struct CvProperties{std::vector<int> values,changes;int getValueByProperty(int p)const{return values[p];}int getChangeByProperty(int p)const{return changes[p];}};
struct CvPlot{CvCity* city;int x,y,criminals;CvGameObject object;CvPlot():city(NULL),x(0),y(0),criminals(0),object(GAMEOBJECT_PLOT){}
 CvCity* getPlotCity()const{return city;}int getNumCriminals()const{return criminals;}const CvGameObject* getGameObject()const{return &object;}
 int getX()const{return x;}int getY()const{return y;}};
struct CvCity{int id,owner,land,training,trainingTurns,happy;bool danger;CvPlot tile;CvProperties properties;CvGameObject object;
 int getID()const{return id;}int getOwner()const{return owner;}int getX()const{return tile.x;}int getY()const{return tile.y;}
 const int* area()const{return &land;} // replaced below by shared area storage
 CvPlot* plot()const{return const_cast<CvPlot*>(&tile);}const CvGameObject* getGameObject()const{return &object;}
 const CvProperties* getPropertiesConst()const{return &properties;}int getProductionUnit()const{return training;}
 int getProductionUnitAI()const{return UNITAI_PROPERTY_CONTROL;}int getProductionTurnsLeft()const{return trainingTurns;}
 bool AI_isDanger()const{return danger;}int happyLevel()const{return happy;}int unhappyLevel(int)const{return 0;}};
static int lands[5];
struct CvSelectionGroup{int id,army,mission,orders;bool busy,force,failDispatch;CvPlot* target;std::vector<CvUnitAI*> members;
 CvSelectionGroup():id(0),army(-1),mission(NO_MISSIONAI),orders(0),busy(false),force(false),failDispatch(false),target(NULL){}
 void init(int i,int){id=i;}int getID()const{return id;}int getArmyID()const{return army;}int getNumUnits()const{return members.size();}
 bool isBusy()const{return busy;}bool AI_isForceSeparate()const{return force;}int AI_getMissionAIType()const{return mission;}
 const std::vector<CvUnitAI*>& units()const{return members;}void clearMissionQueue(){}void AI_setMissionAI(int m,CvPlot* p,void*){mission=m;target=p;}
 CvPlot* AI_getMissionAIPlot()const{return target;}bool pushMissionInternal(int,int,int,int,bool,bool,int,const CvPlot*);
 void pushMission(int,int,int,int,bool,bool,int){++orders;}};
struct CvUnit{virtual ~CvUnit(){}int id,type,role,owner,domain;bool dead,delayed,cargo,moved,hurt,wanted,garrison,canmove,military,reachable;
 int pathTurns;mutable int paths;CvPlot* tile;CvSelectionGroup* group;std::map<int,PromotionKeyedInfo> promotions;
 CvUnit():id(0),type(0),role(UNITAI_PROPERTY_CONTROL),owner(0),domain(DOMAIN_LAND),dead(false),delayed(false),cargo(false),moved(false),hurt(false),wanted(false),garrison(false),canmove(true),military(false),reachable(true),pathTurns(1),paths(0),tile(NULL),group(NULL){}
 int getID()const{return id;}int getOwner()const{return owner;}int getUnitType()const{return type;}int AI_getUnitAIType()const{return role;}
 int getDomainType()const{return domain;}bool isDead()const{return dead;}bool isDelayedDeath()const{return delayed;}bool isCargo()const{return cargo;}
 bool canMove()const{return canmove;}bool hasMoved()const{return moved;}bool isHurt()const{return hurt;}bool isWanted()const{return wanted;}
 bool isMilitaryHappiness()const{return military;}bool AI_isCityGarrison(const CvCity*)const{return garrison;}
 CvPlot* plot()const{return tile;}bool atPlot(const CvPlot* p)const{return tile==p;}CvSelectionGroup* getGroup()const{return group;}
 const Info& getUnitInfo()const{return GC.infos[type];}const std::map<int,PromotionKeyedInfo>& getPromotionKeyedInfo()const{return promotions;}
 bool canJoinGroup(const CvPlot*,const CvSelectionGroup* g)const{return !g->force;}
 void joinGroup(CvSelectionGroup*,bool=false,bool=true);
};
struct CvUnitAI:CvUnit{int m_contractualState;CvUnitAI():m_contractualState(0){}
 static void AI_dispatchCityPropertyRequests(CvPlayerAI&);bool AI_followCityPropertyRequest();
 bool generatePath(const CvPlot* p,int flags,bool reuse,int* turns,int maxTurns)const{assert(flags==MOVE_WITH_CAUTION&&reuse&&maxTurns==9);bool ok=generateSafePathforVulnerable(p,turns);return ok&&pathTurns<=maxTurns;}
 bool generateSafePathforVulnerable(const CvPlot*,int* turns=NULL)const{++paths;if(turns)*turns=pathTurns;return reachable;}
 int getX()const{return tile->x;}int getY()const{return tile->y;}};
struct Criteria{int m_eProperty;bool m_bPropertyBeneficial;};
struct workRequest{int iUnitId,eAIType,iAtX,iAtY;bool bFulfilled;Criteria criteria;};
struct CvContractBroker{std::vector<workRequest> m_workRequests;std::vector<int> removed;
 void removeUnit(int id){removed.push_back(id);}int fulfillCityPropertyRequests(const CvPlot*,const std::vector<int>&);
 void setWorkRequestFulfilled(int i,bool fulfilled){m_workRequests[i].bFulfilled=fulfilled;}
};
struct CvPlayerAI{CvContractBroker broker;CvContractBroker& getContractBroker(){return broker;}std::vector<CvCity*> towns;std::vector<CvUnit*> controllers;bool human,npc;int happiness;
 CvPlayerAI():human(false),npc(false),happiness(0){}int getID()const{return 0;}bool isHumanPlayer()const{return human;}bool isNPC()const{return npc;}
 CvSelectionGroup* addSelectionGroup(){return new CvSelectionGroup();}void deleteSelectionGroup(int){}
 int getCurrentEra()const{return 0;}int getHappyPerMilitaryUnit()const{return happiness;}
 const std::vector<CvCity*>& cities()const{return towns;}const std::vector<CvUnit*>& units()const{return controllers;}
 CvUnit* getUnit(int id)const{for(size_t i=0;i<controllers.size();++i)if(controllers[i]->id==id&&!controllers[i]->dead)return controllers[i];return NULL;}}player;
typedef CvPlayerAI CvPlayer;
#define GET_PLAYER(x) ::player
int stepDistance(int x,int y,int a,int b){return std::max(abs(x-a),abs(y-b));}
void CvUnit::joinGroup(CvSelectionGroup* g,bool,bool rejoin){
 if(group){std::vector<CvUnitAI*>& m=group->members;m.erase(std::find(m.begin(),m.end(),static_cast<CvUnitAI*>(this)));}
 if(!g&&rejoin)g=new CvSelectionGroup();group=g;if(g)g->members.push_back(static_cast<CvUnitAI*>(this));
}
bool CvSelectionGroup::pushMissionInternal(int,int,int,int,bool,bool,int m,const CvPlot* t){
 mission=m;target=const_cast<CvPlot*>(t);if(failDispatch)return false;++orders;return true;}
HELPERS
@@DISPATCH@@
@@BROKER@@
FOLLOW
static IntExprConstant literal;static IntExprVariable variable;static std::vector<CvPropertySourceConstant*> sources;
void source(Info& info,int p,int amount,int object=GAMEOBJECT_CITY,bool active=true){
 CvPropertySourceConstant* s=new CvPropertySourceConstant();s->property=p;s->object=object;s->type=PROPERTYSOURCE_CONSTANT;
 s->relation=RELATION_SAME_PLOT;s->active=active;s->amount=amount;s->expr=&literal;info.mani.sources.push_back(s);sources.push_back(s);}
void init(CvCity& c,int id,int x){c.id=id;c.owner=0;c.land=0;c.tile.city=&c;c.tile.x=x;c.training=-1;c.trainingTurns=2;c.happy=100;c.danger=false;
 c.properties.values.assign(101,0);c.properties.changes.assign(101,0);player.towns.push_back(&c);}
void add(CvUnitAI& u,CvCity& c,int id){u.id=id;u.tile=c.plot();CvSelectionGroup* g=new CvSelectionGroup();g->id=id;u.joinGroup(g);player.controllers.push_back(&u);}
void reset(){player=CvPlayerAI();GC.properties.assign(101,CvPropertyInfo());GC.infos.assign(3,Info());GC.promos.assign(2,Info());GC.lines.assign(2,Line());GC.minimum=2;
 for(int p=0;p<101;++p){GC.properties[p].weight=-50;GC.properties[p].target=0;GC.properties[p].name="CUSTOM";}
 GC.properties[97].weight=50;GC.lines[0].buildup=true;GC.lines[1].buildup=false;}
int main(){
 // Match the real engine API: false disables creation of a replacement group.
 reset();CvCity contractCity;init(contractCity,1,0);CvUnitAI detached;add(detached,contractCity,999);
 detached.joinGroup(NULL,false,false);assert(detached.getGroup()==NULL);assert(splitDispatchController(&detached));assert(detached.getGroup()!=NULL);
 // Generic signs, BuildUp, inactive sources and unknown formulas.
 reset();CvCity a,b;init(a,1,0);init(b,2,3);CvUnitAI u;add(u,a,1);source(GC.infos[0],5,-10);source(GC.infos[0],97,7);
 source(GC.infos[0],5,-2,GAMEOBJECT_PLOT);source(GC.promos[0],5,-5);GC.promos[0].line=0;u.promotions[0].m_bHasPromotion=true;
 std::vector<int> current,mobile;assert(dispatchPropertyCapabilities(&u,&a,current,mobile));assert(current[5]==17&&mobile[5]==10&&current[97]==7&&mobile[97]==7);
 sources.back()->active=false;assert(dispatchPropertyCapabilities(&u,&a,current,mobile)&&current[5]==12);
 sources.back()->expr=&variable;assert(!dispatchPropertyCapabilities(&u,&a,current,mobile));
 // A city explicitly requests three available controllers from its nearest donor.
 reset();CvCity donor,receiver;init(donor,1,0);init(receiver,2,3);donor.properties.changes[5]=-100;receiver.properties.values[5]=300;
 source(GC.infos[0],5,-10);CvUnitAI units[6];for(int i=0;i<6;++i)add(units[i],donor,10+i);
 CvUnitAI::AI_dispatchCityPropertyRequests(player);assert(units[0].getGroup()->getNumUnits()==3);assert(units[0].paths==1);
 assert(units[0].getGroup()->mission==MISSIONAI_PROPERTY_CONTROL_RESPONSE&&units[0].getGroup()->target==receiver.plot());
 assert(units[3].getGroup()->mission==NO_MISSIONAI);assert(units[0].AI_followCityPropertyRequest()); // source city must not cancel departure
 assert(units[0].getGroup()->mission==MISSIONAI_PROPERTY_CONTROL_RESPONSE);
 // Arrival dissolves the batch, making individual surplus units available again.
 for(int i=0;i<3;++i)units[i].tile=receiver.plot();receiver.properties.values[5]=0;
 CvUnitAI::AI_dispatchCityPropertyRequests(player);for(int i=0;i<3;++i)assert(units[i].getGroup()->getNumUnits()==1);
 // Cannot take a unit that is what keeps the donor healthy.
 reset();CvCity stable,needy;init(stable,1,0);init(needy,2,4);stable.properties.values[5]=-20;needy.properties.values[5]=1000;
 source(GC.infos[0],5,-10);CvUnitAI held[5];for(int i=0;i<5;++i)add(held[i],stable,20+i);
 CvUnitAI::AI_dispatchCityPropertyRequests(player);for(int i=0;i<5;++i)assert(held[i].paths==0&&held[i].getGroup()->mission==NO_MISSIONAI);
 // Failed dispatch must not spend donor surplus or reserve imaginary assistance.
 reset();CvCity d,r;init(d,1,0);init(r,2,5);d.properties.changes[5]=-100;r.properties.values[5]=200;source(GC.infos[0],5,-10);
 CvUnitAI fail[5];for(int i=0;i<5;++i){add(fail[i],d,30+i);fail[i].getGroup()->failDispatch=true;}
 CvUnitAI::AI_dispatchCityPropertyRequests(player);for(int i=0;i<5;++i){assert(fail[i].getGroup()->getNumUnits()==1);assert(fail[i].getGroup()->mission!=MISSIONAI_PROPERTY_CONTROL_RESPONSE);}
 // Protect happiness, garrisons, wounded units, existing contracts and human play.
 reset();CvCity safe,want;init(safe,1,0);init(want,2,3);safe.properties.changes[5]=-100;safe.happy=0;want.properties.values[5]=1000;
 source(GC.infos[0],5,-10);CvUnitAI keep[6];for(int i=0;i<6;++i)add(keep[i],safe,40+i);
 keep[0].garrison=true;keep[1].hurt=true;keep[2].military=true;player.happiness=1;keep[3].m_contractualState=CONTRACTUAL_STATE_FOUND_WORK;keep[4].m_contractualState=CONTRACTUAL_STATE_AWAITING_ANSWER;keep[5].getGroup()->mission=99;
 CvUnitAI::AI_dispatchCityPropertyRequests(player);for(int i=0;i<6;++i)assert(keep[i].paths==0);
 player.human=true;assert(!keep[0].AI_followCityPropertyRequest());CvUnitAI::AI_dispatchCityPropertyRequests(player);assert(keep[0].paths==0);
 // Stationed support belonging to an army or committed contract is not split.
 reset();CvCity camp;init(camp,1,0);source(GC.infos[0],5,-10);CvUnitAI attached[4];
 for(int i=0;i<4;++i)add(attached[i],camp,160+i);
 attached[1].joinGroup(attached[0].getGroup());attached[0].getGroup()->army=3;attached[0].getGroup()->mission=MISSIONAI_PROPERTY_CONTROL_MAINTAIN;attached[0].getGroup()->target=camp.plot();
 attached[3].joinGroup(attached[2].getGroup());attached[2].getGroup()->mission=MISSIONAI_PROPERTY_CONTROL_MAINTAIN;attached[2].getGroup()->target=camp.plot();attached[2].m_contractualState=attached[3].m_contractualState=CONTRACTUAL_STATE_FOUND_WORK;
 CvUnitAI::AI_dispatchCityPropertyRequests(player);assert(attached[0].getGroup()==attached[1].getGroup()&&attached[0].getGroup()->getNumUnits()==2);
 assert(attached[2].getGroup()==attached[3].getGroup()&&attached[2].getGroup()->getNumUnits()==2);
 // Threatened cities retain their controllers even when their properties are healthy.
 reset();CvCity threatened,other;init(threatened,1,0);init(other,2,3);threatened.danger=true;threatened.properties.changes[5]=-100;other.properties.values[5]=1000;
 source(GC.infos[0],5,-10);CvUnitAI guard[5];for(int i=0;i<5;++i)add(guard[i],threatened,50+i);CvUnitAI::AI_dispatchCityPropertyRequests(player);for(int i=0;i<5;++i)assert(guard[i].paths==0);
 // Existing incoming members and fast local production prevent duplicate dispatch.
 reset();CvCity old,newCity;init(old,1,0);init(newCity,2,4);old.properties.changes[5]=-100;newCity.properties.values[5]=80;source(GC.infos[0],5,-10);
 CvUnitAI arriving,available[5];add(arriving,old,60);arriving.getGroup()->mission=MISSIONAI_PROPERTY_CONTROL_RESPONSE;arriving.getGroup()->target=newCity.plot();arriving.pathTurns=2;
 for(int i=0;i<5;++i)add(available[i],old,61+i);CvUnitAI::AI_dispatchCityPropertyRequests(player);assert(arriving.paths==1);for(int i=0;i<5;++i)assert(available[i].paths==0);
 reset();CvCity training,stock;init(training,2,4);init(stock,1,0);stock.properties.changes[5]=-100;training.properties.values[5]=70;training.training=0;
 source(GC.infos[0],5,-10);CvUnitAI free[5];for(int i=0;i<5;++i)add(free[i],stock,80+i);CvUnitAI::AI_dispatchCityPropertyRequests(player);for(int i=0;i<5;++i)assert(free[i].paths==0);
 // Donor budgets are cumulative; incoming help is not a license to strip a donor.
 CityPropertyDispatch::Budget budget(101);budget.need[5]=-200;budget.present[5]=6;budget.minimum[5]=2;
 std::vector<int> amount(101,0);amount[5]=10;assert(CityPropertyDispatch::canRelease(budget,amount));CityPropertyDispatch::release(budget,amount);
 assert(CityPropertyDispatch::canRelease(budget,amount));CityPropertyDispatch::release(budget,amount);assert(!CityPropertyDispatch::canRelease(budget,amount));

 // Nearest valid donor first; unreachable nearer donor must not hide a valid farther one.
 reset();CvCity nearCity,farCity,request;init(nearCity,1,0);init(farCity,2,15);init(request,3,2);
 nearCity.properties.changes[5]=-100;farCity.properties.changes[5]=-100;request.properties.values[5]=100;
 source(GC.infos[0],5,-10);CvUnitAI nearUnits[5],farUnits[5];for(int i=0;i<5;++i){add(nearUnits[i],nearCity,100+i);nearUnits[i].reachable=false;add(farUnits[i],farCity,110+i);}
 CvUnitAI::AI_dispatchCityPropertyRequests(player);assert(nearUnits[0].paths==1&&farUnits[0].paths==1);
 assert(farUnits[0].getGroup()->target==request.plot());
 // Receiver urgency wins over proximity: limited help goes to the worse deficit first.
 reset();CvCity depot,nearNeed,urgentNeed;init(depot,1,0);init(nearNeed,2,1);init(urgentNeed,3,5);
 depot.properties.changes[5]=-100;nearNeed.properties.values[5]=100;urgentNeed.properties.values[5]=300;
 source(GC.infos[0],5,-10);CvUnitAI limited[5];for(int i=0;i<5;++i)add(limited[i],depot,300+i);
 CvUnitAI::AI_dispatchCityPropertyRequests(player);
 assert(limited[0].getGroup()->target==urgentNeed.plot());
 assert(limited[1].getGroup()==limited[0].getGroup()&&limited[2].getGroup()==limited[0].getGroup());
 assert(limited[3].getGroup()->mission!=MISSIONAI_PROPERTY_CONTROL_RESPONSE);
 // Nine-turn help boundary: reject ten-turn donors, accept the nine-turn alternative.
 reset();CvCity slow,fast,urgent;init(slow,1,0);init(fast,2,15);init(urgent,3,2);
 slow.properties.changes[5]=-100;fast.properties.changes[5]=-100;urgent.properties.values[5]=100;
 source(GC.infos[0],5,-10);CvUnitAI slowUnits[5],fastUnits[5];
 for(int i=0;i<5;++i){add(slowUnits[i],slow,200+i);slowUnits[i].pathTurns=10;add(fastUnits[i],fast,210+i);fastUnits[i].pathTurns=9;}
 CvUnitAI::AI_dispatchCityPropertyRequests(player);
 assert(slowUnits[0].paths==1&&slowUnits[0].getGroup()->mission==MISSIONAI_PROPERTY_CONTROL_MAINTAIN);
 assert(fastUnits[0].paths==1&&fastUnits[0].getGroup()->target==urgent.plot());
 // A promotion that only helps after BuildUp cannot be promised at arrival.
 reset();CvCity boost,problem;init(boost,1,0);init(problem,2,3);boost.properties.changes[5]=-100;problem.properties.values[5]=100;
 source(GC.promos[0],5,-20);GC.promos[0].line=0;CvUnitAI fortified[5];for(int i=0;i<5;++i){add(fortified[i],boost,130+i);fortified[i].promotions[0].m_bHasPromotion=true;}
 CvUnitAI::AI_dispatchCityPropertyRequests(player);for(int i=0;i<5;++i)assert(fortified[i].paths==0);
 // Retire only covered stationary requests for the correct property/city.
 reset();CvCity client;init(client,1,0);std::vector<int> residual(101,5);residual[97]=0;
 for(int i=0;i<7;++i){workRequest w;w.bFulfilled=false;w.iUnitId=-1;w.eAIType=UNITAI_PROPERTY_CONTROL;w.iAtX=0;w.iAtY=0;w.criteria.m_eProperty=97;w.criteria.m_bPropertyBeneficial=true;
 if(i==1)w.iUnitId=123;if(i==2)w.criteria.m_eProperty=5;if(i==3)w.iAtX=8;if(i==4)w.eAIType=99;if(i==5)w.criteria.m_eProperty=-1;if(i==6)w.criteria.m_bPropertyBeneficial=false;player.broker.m_workRequests.push_back(w);}
 assert(player.broker.fulfillCityPropertyRequests(client.plot(),residual)==1);assert(player.broker.m_workRequests[0].bFulfilled);
 for(int i=1;i<7;++i)assert(!player.broker.m_workRequests[i].bFulfilled);
 // Generic multi-property release/reservation policy vs an independent integer oracle.
 unsigned seed=177;int comparisons=0;
 for(int world=0;world<20000;++world){CityPropertyDispatch::Budget d(101),r(101);std::vector<int> effect(101),moving(101);bool expected=true;
  for(int p=0;p<101;++p){seed=seed*1664525U+1013904223U;d.need[p]=int(seed%2001)-1500;d.present[p]=seed%10;d.minimum[p]=seed%3;effect[p]=(seed>>8)%11;moving[p]=int((seed>>12)%15)-5;r.need[p]=int(seed%501)-250;
   if(effect[p]>0&&(d.present[p]<=d.minimum[p]||d.need[p]+effect[p]*10>0))expected=false;}
  assert(CityPropertyDispatch::canRelease(d,effect)==expected);
  CityPropertyDispatch::Budget old=d,before=r;CityPropertyDispatch::release(d,effect);CityPropertyDispatch::reserve(r,moving,3);
  for(int p=0;p<101;++p){assert(d.need[p]==old.need[p]+effect[p]*10);assert(r.need[p]==before.need[p]-moving[p]*7);++comparisons;}
 }
 assert(comparisons==2020000);
 printf("PASS 2020000 generic property budget comparisons against independent oracle\n");
 printf("PASS actual city dispatcher: batch reservation, one group path, donor/BuildUp safety, signed generic properties, invalid formulas, failed orders, training, incoming units, contracts, happiness and garrisons\n");
}
'''
fixture = fixture.replace('return &land;', 'return &lands[land];').replace('struct CvCity{', 'extern int lands[5];\nstruct CvCity{').replace('static int lands[5];','int lands[5];')
helpers = '\n'.join(function(cpp,sig)+(';' if sig.startswith('struct ') else '') for sig in (
    'bool dispatchPropertySources(', 'bool dispatchPropertyCapabilities(', 'CityPropertyDispatch::Budget dispatchCityBudget(',
    'bool splitDispatchController(', 'struct DispatchController', 'struct DispatchCity', 'struct DispatchNeed', 'void propertyDispatchTrace('))
fixture = fixture.replace('HELPERS', loops(helpers)).replace('@@DISPATCH@@', loops(function(cpp,'void CvUnitAI::AI_dispatchCityPropertyRequests('))).replace('@@BROKER@@', function((ROOT/'Sources/CvContractBroker.cpp').read_text(encoding='latin1'),'int CvContractBroker::fulfillCityPropertyRequests(')).replace('FOLLOW', function(cpp,'bool CvUnitAI::AI_followCityPropertyRequest('))
previous = os.environ.get('CL')
os.environ['CL'] = '/GR ' + (previous or '')
try:
    compile_and_run(fixture, 'city_property_requests')
finally:
    if previous is None: os.environ.pop('CL', None)
    else: os.environ['CL'] = previous
