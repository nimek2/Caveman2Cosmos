#pragma once
#include "CvUnitAI.h"
#include "MapUnits.h"
#include "CvSelectionGroup.h"
#include "CvSelectionGroupAI.h"
#include "CvPlot.h"
#include "CvMap.h"
#include "CvViewport.h"
#include "CvGameCoreUtils.h"
#include "CvDLLEntityIFaceBase.h"
#include <queue>
#include <functional>
namespace WorldTurn {

// Independent identities let the native renderer resolve a graphical unit's
// own group/head without ever redirecting lookups of real world objects.
class GraphicalGroup:public CvSelectionGroupAI {
public:
 GraphicalGroup(int id,int owner){init(id,(PlayerTypes)owner);m_units.insertAtEnd(IDInfo((PlayerTypes)owner,id));}
};
struct GraphicalObject {CvUnit* unit;GraphicalGroup* group;GraphicalObject():unit(NULL),group(NULL){} };
typedef std::map<std::pair<int,int>,GraphicalObject> GraphicalObjects;
static GraphicalObjects graphicalObjects;
static int nextGraphicalId=0x70000000;
CvUnit* graphicalUnit(int owner,int id){
 if(id<0x70000000||onWorker()||inSimulation())return NULL;
 GraphicalObjects::const_iterator i=graphicalObjects.find(std::make_pair(owner,id));
 return i==graphicalObjects.end()?NULL:i->second.unit;
}
CvSelectionGroup* graphicalGroup(int owner,int id){
 if(id<0x70000000||onWorker()||inSimulation())return NULL;
 GraphicalObjects::const_iterator i=graphicalObjects.find(std::make_pair(owner,id));
 return i==graphicalObjects.end()?NULL:i->second.group;
}
int registerGraphicalCopy(CvUnit* unit,int owner){
 int id;
 do{id=nextGraphicalId++;}while(GET_PLAYER((PlayerTypes)owner).getUnit(id)||GET_PLAYER((PlayerTypes)owner).getSelectionGroup(id));
 GraphicalObject object;object.unit=unit;object.group=new GraphicalGroup(id,owner);
 try{graphicalObjects.insert(std::make_pair(std::make_pair(owner,id),object));}catch(...){delete object.group;throw;}
 return id;
}
static void unregisterGraphicalCopy(int owner,int id){
 GraphicalObjects::iterator i=graphicalObjects.find(std::make_pair(owner,id));
 if(i!=graphicalObjects.end()){GraphicalGroup* group=i->second.group;graphicalObjects.erase(i);delete group;}
}

CvUnit* previewCombatUnit(const CvUnit* unit){
 if(!active||active->unitPreview.units.empty()||onWorker())return NULL;
 // The EXE reads combat partners while animating and removing missions, also
 // outside an input frame. Only unregistered graphical copies get this link.
 for(UnitPreviews::Units::const_iterator i=active->unitPreview.units.begin();i!=active->unitPreview.units.end();++i){
  const UnitMotionPreview& p=i->second;
  if(p.actor==unit)return p.defender;
  if(p.defender==unit)return p.actor;
 }
 return NULL;
}
static CvUnit* readyHead(CvSelectionGroup* group){
 if(!group || !group->readyToSelect())return NULL;
 CvUnit* unit=group->getHeadUnit();
 if(!unit || !unit->plot() || unit->isDelayedDeath() || unit->isCargo()
    || !unit->canMove() || !unit->isInViewport() || !unit->plot()->isActiveVisible(false)
    || (GC.viewportsEnabled() && GC.getCurrentViewport()->isRollingTerrainDeferred(*unit->plot())))return NULL;
 return unit;
}

// A group that can take an ordinary visible step without a battle, boarding
// or splitting up can already use the preview. Keep the other groups available.
static bool independentMove(CvUnit& head){
 if(head.getDomainType()!=DOMAIN_LAND && head.getDomainType()!=DOMAIN_SEA)return false;
 for(int d=0;d<NUM_DIRECTION_TYPES;++d){
  const CvPlot* to=plotDirection(head.getX(),head.getY(),(DirectionTypes)d);
  if(!to || !to->isInViewport() || !to->isActiveVisible(false) || to->isVisibleEnemyUnit(&head))continue;
  bool all=true;
  foreach_(const CvUnit* unit,head.getGroup()->units()){
   if(unit->isCargo() || !unit->canEnterPlot(to,MoveCheck::IgnoreLoad)){all=false;break;}
  }
  if(all)return true;
 }
 return false;
}

static void prepareUnitCycle(int previous){
 CvPlayer& player=GET_PLAYER((PlayerTypes)active->owner);
 const CvPlot* focus=originalDll()->getInterfaceIFace()->getLookAtPlot();
 typedef std::pair<int,int> Rank;
 typedef std::pair<Rank,int> Candidate;
 std::vector<Candidate> candidates;
 for(CLLNode<int>* node=player.headGroupCycleNode();node;node=player.nextGroupCycleNode(node)){
  CvUnit* unit=readyHead(player.getSelectionGroup(node->m_data));
  if(!unit)continue;
  const int distance=previous==unit->getID() ? -1 : focus ?
   plotDistance(focus->getX(),focus->getY(),unit->getX(),unit->getY()) : 0;
  candidates.push_back(Candidate(Rank(independentMove(*unit)?0:1,distance),node->m_data));
 }
 std::sort(candidates.begin(),candidates.end());
 std::vector<int>& order=active->unitPreview.cycle;
 order.clear();
 for(size_t i=0;i<candidates.size();++i)order.push_back(candidates[i].second);
 GC.getCurrentViewport()->getMapOffset(active->unitPreview.cycleX,active->unitPreview.cycleY);
 // W must still reach the preview after moving from an empty viewport.
 active->view.unitCycle=true;
}

bool cycleUnitInput(bool forward,bool workers,bool camera){
 CvDLLInterfaceIFaceBase* ui=originalDll()->getInterfaceIFace();
 const UnitPreviews& previews=active->unitPreview;
 int x,y;
 GC.getCurrentViewport()->getMapOffset(x,y);
 if(x!=previews.cycleX || y!=previews.cycleY)prepareUnitCycle(-1);
 const std::vector<int>& order=previews.cycle;
 // Consume the request even if no group is available. Falling through
 // to live cycling can start automatic moves while the AI owns the turn.
 if(order.empty())return true;
 const CvUnit* selected=ui->getHeadSelectedUnit();
 size_t at=forward ? order.size()-1 : 0;
 if(selected && selected->getOwner()==active->owner){
  for(size_t i=0;i<order.size();++i)if(order[i]==selected->getGroupID()){at=i;break;}
 }
 CvPlayer& player=GET_PLAYER((PlayerTypes)active->owner);
 for(size_t i=0;i<order.size();++i){
  at=(at+(forward?1:order.size()-1))%order.size();
  CvSelectionGroup* group=player.getSelectionGroup(order[at]);
  CvUnit* unit=readyHead(group);
  if(!unit || (workers && !group->hasWorker()) ||
     previews.actions.count(unit->getID()) || previews.units.count(std::make_pair(active->owner,unit->getID())))continue;
  CvPlot* plot=unit->plot();
  // A resident plot can still have paged-out unit models. Make the
  // selected model the visible member of its stack before returning to EXE.
  if(!plot->isGraphicsVisible(ECvPlotGraphics::UNIT))plot->updateGraphics(ECvPlotGraphics::UNIT);
  if(unit==selected && !CvUnit::isRealEntity(unit->getEntity()))ui->clearSelectionList();
  unit->reloadEntity(true,true);
  if(!CvUnit::isRealEntity(unit->getEntity()))continue;
  ui->clearSelectedCities();
  ui->selectUnit(unit,true,false,false);
  plot->updateCenterUnit();
  // Selection still needs an identity for the HUD. A GPU actor has no
  // native scene to unhide when the camera cycles through groups.
  if (!MapUnits::fluidGraphics()){
   unit->setPagingGraphicsHidden(false);
   unit->setVisible(true);
  }
  if(camera)ui->lookAt(plot->getPoint(),CAMERALOOKAT_IMMEDIATE);
  return true;
 }
 return true;
}
static CvUnit* graphicalCopy(const CvUnit& unit){
 CvUnitAI* copy=new CvUnitAI;
 try{copy->initInputPreview(unit);}catch(...){const int owner=copy->getOwner(),id=copy->getID();delete copy;unregisterGraphicalCopy(owner,id);throw;}
 return copy;
}
static void destroyGraphicalCopy(CvUnit*& unit){
 if(!unit)return;
 originalDll()->getInterfaceIFace()->removeFromSelectionList(unit);
 const int owner=unit->getOwner(),id=unit->getID();
 delete unit;unit=NULL;unregisterGraphicalCopy(owner,id);
}
void clearUnitPresentation(){
 if(!active)return;
 UnitPreviews& previews=active->unitPreview;
 for(UnitPreviews::Units::iterator i=previews.units.begin();i!=previews.units.end();++i){
  UnitMotionPreview& p=i->second;
  if(p.gpu){MapUnits::clearPreview(p);continue;}
  destroyGraphicalCopy(p.defender);destroyGraphicalCopy(p.actor);
  CvUnit* unit=GET_PLAYER((PlayerTypes)p.owner).getUnit(p.id);
  if(unit&&unit->plot()&&CvUnit::isRealEntity(unit->getEntity()))
   unit->setVisible(unit->plot()->isActiveVisible(false)&&!unit->isInvisible(GC.getGame().getActiveTeam(),true));
  if(p.defenderOwner>=0){
   CvUnit* defender=GET_PLAYER((PlayerTypes)p.defenderOwner).getUnit(p.defenderId);
   if(defender&&defender->plot()&&CvUnit::isRealEntity(defender->getEntity()))
    defender->setVisible(defender->plot()->isActiveVisible(false)&&!defender->isInvisible(GC.getGame().getActiveTeam(),true));
  }
 }
 LandscapeOverlays::previewSight(previews.sight,true);
 previews.sight.clear();
 for(const auto& job:previews.actions)if(job.second.temporary)MapUnits::clearWorker(&job.second);
 previews.actions.clear();
 for(const auto& shot:previews.bombardments)MapUnits::clearBombard(&shot.second);
 previews.units.clear();previews.cycle.clear();previews.enabled=false;
}
static bool routeVisible(const CvPlot& plot){
 const auto& sight=active->unitPreview.sight;
 if(sight.empty())return plot.isActiveVisible(false);
 auto it=sight.find(GC.getMap().plotNum(plot.getX(),plot.getY()));
 // A newly observed occupied tile needs real detection and diplomacy first.
 if(it==sight.end())return plot.isActiveVisible(false);
 return it->second>0&&(plot.isActiveVisible(false)||(!plot.isUnit()&&!plot.isCity()));
}
// A private, read-only shortest-path search. Never reuse/reset the worker's
// path generator: it may be parked with iterators into its current path.
static bool previewPath(const CvUnit& unit,int from,int to,int budget,std::vector<int>& path){
 CvMap& map=GC.getMap();const int count=map.numPlots();
 // No map-sized allocation for a direct step. A contested or illegal
 // destination still follows the ordinary path and combat checks below.
 const CvPlot* start=map.plotByIndex(from);
 CvPlot* goal=map.plotByIndex(to);
 if(MapUnits::fluidGraphics()&&stepDistance(start->getX(),start->getY(),goal->getX(),goal->getY())==1
    && !goal->isVisibleEnemyUnit(&unit) && unit.canEnterPlot(goal,MoveCheck::IgnoreLocation|MoveCheck::IgnoreLoad)
    && unit.getDeclareWarMove(goal)==NO_TEAM){
  path.push_back(to);return true;
 }
 std::vector<int> distance(count,MAX_INT),parent(count,-1);
 typedef std::pair<int,int> Node;
 std::priority_queue<Node,std::vector<Node>,std::greater<Node> > open;
 distance[from]=0;open.push(Node(0,from));
 while(!open.empty()){
  const Node node=open.top();open.pop();if(node.first!=distance[node.second])continue;
  if(node.second==to)break;
  if(node.first>=budget)continue;
  CvPlot* current=map.plotByIndex(node.second);
  for(int direction=0;direction<NUM_DIRECTION_TYPES;++direction){
   CvPlot* next=plotDirection(current->getX(),current->getY(),(DirectionTypes)direction);
   // Never disclose unseen terrain or units through a speculative move.
   if(!next || !next->isInViewport() || !routeVisible(*next))continue;
   const int index=map.plotNum(next->getX(),next->getY());
   const bool attack=index==to&&next->isVisibleEnemyUnit(&unit);
   const MoveCheck::flags flags=MoveCheck::IgnoreLocation|MoveCheck::IgnoreLoad|(attack?MoveCheck::Attack:MoveCheck::None);
   if(!unit.canEnterPlot(next,flags))continue;
   if(attack&&!next->getBestDefender(NO_PLAYER,unit.getOwner(),&unit,true))continue;
   const int cost=std::max(1,next->movementCost(&unit,current));
   if(node.first>MAX_INT-cost||node.first+cost>=distance[index])continue;
   distance[index]=node.first+cost;parent[index]=node.second;open.push(Node(distance[index],index));
  }
 }
 if(parent[to]<0)return false;
 for(int at=to;at!=from;at=parent[at])path.push_back(at);
 std::reverse(path.begin(),path.end());return true;
}
static void markStableBattle(UnitMotionPreview& p,CvUnit& a,CvUnit& d,const CvMessageData* order){
 if(!p.gpu||!p.path.empty()||!a.isHuman()||!a.plot()->isActiveVisible(false)
    ||!d.plot()->isActiveVisible(false)||d.isInvisible(a.getTeam(),false))return;
 if(!early||worldPending||!Multitask::movementSettled(d)
    ||a.getGroup()->getNumUnits()!=1||a.isFighting()||d.isFighting()||d.isDelayedDeath()
    ||d.plot()->isCity()||a.plot()!=GC.getMap().plotByIndex(p.position)
    ||stepDistance(a.getX(),a.getY(),d.getX(),d.getY())!=1
    ||d.plot()->getNumVisibleEnemyDefenders(&a)!=1)return;
 for(const auto& entry:active->unitPreview.units)
  if(&entry.second!=&p && entry.second.combatPlot==p.combatPlot)return;
 // Only inspect visible neighbours of these two tiles. A nearby unfinished
 // hostile move can still invalidate either participant.
 foreach_(const CvPlot* tile,d.plot()->rect(2,2)){
  if(!tile->isActiveVisible(false)||!tile->isUnit())continue;
  foreach_(const CvUnit* other,tile->units()){
   if(other->getOwner()==a.getOwner()||other->getOwner()==d.getOwner()
      ||other->isInvisible(a.getTeam(),false)||!other->canMove())continue;
   if((atWar(other->getTeam(),a.getTeam())||atWar(other->getTeam(),d.getTeam()))
      &&!Multitask::movementSettled(*other))return;
  }
 }
 StableBattle& b=active->unitPreview.battles[a.getID()];
 b.order=order;b.from=p.position;b.to=p.combatPlot;
 b.defenderOwner=d.getOwner();b.defender=d.getID();
 b.attackerDamage=a.getDamage();b.defenderDamage=d.getDamage();
}
static void previewAction(const CvNetPushMission& command,CvUnit& unit){
 CvSelectionGroup* group=unit.getGroup();
 if(!group || !unit.plot() || unit.isDelayedDeath() || !unit.canMove()
    || (command.planningShift() && group->getLengthMissionQueue()))return;
 const MissionTypes mission=command.planningMission();
 ActionPreview action={ACTIVITY_HOLD,NO_MISSION,NO_BUILD,false};
 switch(mission){
 case MISSION_ESPIONAGE:
  if(!active->spyTargets.count(&command))return;
  action.activity=ACTIVITY_MISSION;
  break;
 case MISSION_BUILD:
  if(command.planningX()<0 || command.planningX()>=GC.getNumBuildInfos())return;
  action.activity=ACTIVITY_MISSION;
  action.build=BuildTypes(command.planningX());
  break;
 case MISSION_SKIP:break;
 case MISSION_FORTIFY:case MISSION_SLEEP:case MISSION_ESPIONAGE_SLEEP:
  action.activity=ACTIVITY_SLEEP;action.sleep=mission==MISSION_FORTIFY?MISSION_FORTIFY:MISSION_SLEEP;break;
 case MISSION_HEAL:action.activity=ACTIVITY_HEAL;action.sleep=MISSION_SLEEP;break;
 case MISSION_SENTRY:action.activity=ACTIVITY_SENTRY;break;
 case MISSION_AIRPATROL:action.activity=ACTIVITY_INTERCEPT;break;
 case MISSION_SEAPATROL:action.activity=ACTIVITY_PATROL;break;
 case MISSION_PLUNDER:action.activity=ACTIVITY_PLUNDER;break;
 case MISSION_BUILDUP:case MISSION_AUTO_BUILDUP:case MISSION_HEAL_BUILDUP:
  action.activity=mission==MISSION_HEAL_BUILDUP?ACTIVITY_HEAL:ACTIVITY_SLEEP;
  action.sleep=mission;
  break;
#ifdef _MOD_SENTRY
 case MISSION_SENTRY_WHILE_HEAL:action.activity=ACTIVITY_SENTRY_WHILE_HEAL;break;
 case MISSION_SENTRY_NAVAL_UNITS:action.activity=ACTIVITY_SENTRY_NAVAL_UNITS;break;
 case MISSION_SENTRY_LAND_UNITS:action.activity=ACTIVITY_SENTRY_LAND_UNITS;break;
 case MISSION_MOVE_TO_SENTRY:return;
#endif
 case MISSION_ROUTE_TO:case MISSION_MOVE_TO_UNIT:case MISSION_GOTO:case MISSION_SHADOW:
  return; // path orders may leave moves available
 default:
  // A destination, successful interception or hit cannot be promised here.
  // Reserve the issuer only. The FIFO keeps the full original payload.
  if(mission<0 || mission>=GC.getNumMissionInfos()
     || (mission>=MISSION_DIE_ANIMATION && mission<=MISSION_MULTI_DESELECT))return;
  action.activity=ACTIVITY_MISSION;
  break;
 }
 // A shifted order after a route belongs to the FIFO, not the current tile.
 UnitPreviews& previews=active->unitPreview;
 foreach_(CvUnit* member,group->units()){
  if(previews.units.count(std::make_pair(active->owner,member->getID())))return;
 }
 if(!group->canStartMission(mission,command.planningX(),command.planningY(),unit.plot()))return;
 bool workerShown=false;
 foreach_(CvUnit* member,group->units()){
  if(mission==MISSION_BOMBARD && MapUnits::fluidGraphics() && member->canMove()
     && !member->isDelayedDeath() && !previews.bombardments.count(member->getID())
     && member->canBombard(unit.plot())){
   CvCity* city=member->bombardTarget(unit.plot());
   CvPlot* target=city?city->plot():member->bombardImprovementTarget(unit.plot());
   if(target){
    BombardFrame& shot=previews.bombardments[member->getID()];
    shot.order=&command;shot.group=group->getID();
    shot.from=GC.getMap().plotNum(unit.getX(),unit.getY());
    shot.to=GC.getMap().plotNum(target->getX(),target->getY());
    if(!MapUnits::previewBombard(*member,*target,&shot))previews.bombardments.erase(member->getID());
   }
  }
  ActionPreview& display=previews.actions[member->getID()];
  display=action;
  if(mission==MISSION_BUILD && !member->canBuild(unit.plot(),action.build))display.build=NO_BUILD;
  if(display.build!=NO_BUILD && !workerShown){
   display.temporary=MapUnits::previewWorker(*member,&display);
   workerShown=display.temporary || MapUnits::retained(*member);
  }
  if(!display.temporary && (action.activity!=ACTIVITY_MISSION || display.build!=NO_BUILD))MapUnits::previewActivity(*member);
 }
}

bool previewUnitMessage(CvMessageData* message){
 if(message->getType()!=GAMEMESSAGE_PUSH_MISSION)return false;
 CvNetPushMission& command=*static_cast<CvNetPushMission*>(message);
 if(command.planningPlayer()!=active->owner)return true;
 CvUnit* unit=GET_PLAYER(command.planningPlayer()).getUnit(command.planningUnit());
 if(command.planningMission()!=MISSION_MOVE_TO){
  if(unit)previewAction(command,*unit);
  return true;
 }
 CvPlot* target=GC.getMap().plot(command.planningX(),command.planningY());
 if(!unit||!target||!unit->plot()||!unit->getGroup()||unit->isCargo()||unit->isDelayedDeath()
    ||unit->getDomainType()==DOMAIN_AIR||!unit->isInViewport()||!target->isInViewport()
    ||!routeVisible(*target)||!unit->canMove())return true;
 UnitPreviews& previews=active->unitPreview;
 const std::pair<int,int> key(unit->getOwner(),unit->getID());
 UnitPreviews::Units::iterator existing=previews.units.find(key);
 UnitMotionPreview initial;
 if(existing==previews.units.end()){
  initial.owner=unit->getOwner();initial.id=unit->getID();
  initial.position=GC.getMap().plotNum(unit->getX(),unit->getY());initial.remaining=unit->maxMoves();
 }
 UnitMotionPreview& state=existing==previews.units.end()?initial:existing->second;
 if(state.combatPlot>=0 || (existing!=previews.units.end()&&!state.gpu&&!state.actor))return true; // A fight has no speculative winner or onward path.
 // A second click follows the move the player has already watched.
 // Without queuing, the engine drops it while the real group is still busy.
 if(existing!=previews.units.end() && (state.next || state.moving))command.appendPlannedMove();
 const bool append=command.planningShift()&&state.next<state.path.size();
 const int from=append?state.path.back():state.position;
 int remaining=append?state.pathMoves.back():state.remaining;
 std::vector<int> path;
 const int destination=GC.getMap().plotNum(target->getX(),target->getY());
 if(from==destination||remaining<=0||!previewPath(*unit,from,destination,remaining,path))return true;
 if(existing==previews.units.end()){
  initial.gpu=MapUnits::fluidGraphics();
  if(!initial.gpu)initial.actor=graphicalCopy(*unit);
  previews.units.insert(std::make_pair(key,initial));
 }
 UnitMotionPreview& p=previews.units.find(key)->second;
 if(!append){
  if(p.actor){
   originalDll()->getEntityIFace()->StopAnimation(p.actor->getEntity());
   p.actor->positionInputPreview(*GC.getMap().plotByIndex(p.position));p.actor->SetPosition(p.actor->plot());
  }
  p.path.clear();p.pathMoves.clear();p.pathCosts.clear();p.orders.clear();p.next=0;p.moving=false;
 }
 CvPlot* previous=GC.getMap().plotByIndex(from);
 for(unsigned i=0;i<path.size()&&remaining>0;++i){
  CvPlot* next=GC.getMap().plotByIndex(path[i]);
  if(next->isVisibleEnemyUnit(unit)){
   CvUnit* defender=next->getBestDefender(NO_PLAYER,unit->getOwner(),unit,true);
   if(defender){
    p.combatPlot=path[i];p.defenderOwner=defender->getOwner();p.defenderId=defender->getID();
    if(!command.planningShift())markStableBattle(p,*unit,*defender,message);
   }
   break;
  }
  if(p.gpu){
   bool ready=true;
   foreach_(const CvUnit* member,unit->getGroup()->units()){
    if(member->isCargo()||!member->canMove()||member->getDeclareWarMove(next)!=NO_TEAM
       ||!member->canEnterPlot(next,MoveCheck::IgnoreLocation|MoveCheck::IgnoreLoad)){ready=false;break;}
   }
   if(!ready)break;
  }
  const int cost=next->movementCost(unit,previous);
  remaining=std::max(0,remaining-cost);
  p.orders.push_back(message);p.pathCosts.push_back(cost);
  p.path.push_back(path[i]);p.pathMoves.push_back(remaining);previous=next;
 }
 return true;
}
// Account for the observer leaving as well as entering. Retain discovered
// terrain at zero observers. No contact, events or plot groups during AI.
static void projectSight(UnitPreviews& previews,const CvUnit& unit,const CvPlot& center,int change){
 const TeamTypes team=unit.getTeam();
 const int range=unit.visibilityRange(&center);
 for(int dx=-range;dx<=range;++dx)for(int dy=-range;dy<=range;++dy){
  const CvPlot* tile=plotXY(center.getX(),center.getY(),dx,dy);
  if(!tile||!center.canSeePlot(tile,team))continue;
  const int index=GC.getMap().plotNum(tile->getX(),tile->getY());
  auto it=previews.sight.find(index);
  if(it==previews.sight.end()){
   const int count=tile->getVisibilityCount(team)+tile->getStolenVisibilityCount(team);
   it=previews.sight.insert(std::make_pair(index,count)).first;
  }
  it->second+=change;
 }
}
static void arrive(UnitPreviews& previews,DWORD now){
 bool update=false;
 for(auto& step:previews.shown){
  if(step.applied||(LONG)(now-step.arrival)<0)continue;
  step.applied=true;
  if(step.owner!=active->owner||!LandscapeOverlays::previewFogReady())continue;
  const CvUnit* unit=GET_PLAYER((PlayerTypes)step.owner).getUnit(step.id);
  if(!unit||unit->getGroupID()!=step.group||unit->isDelayedDeath()||!unit->getGroup())continue;
  const CvPlot* from=GC.getMap().plotByIndex(step.from);
  const CvPlot* to=GC.getMap().plotByIndex(step.to);
  foreach_(const CvUnit* member,unit->getGroup()->units()){
   if(member->isCargo()||member->isDelayedDeath())continue;
   projectSight(previews,*member,*from,-1);
   projectSight(previews,*member,*to,1);
  }
  update=true;
 }
 if(update)LandscapeOverlays::previewSight(previews.sight,false);
}
void advanceUnitPresentation(){
 UnitPreviews& previews=active->unitPreview;const DWORD now=GetTickCount();
 for(UnitPreviews::Units::iterator i=previews.units.begin();i!=previews.units.end();++i){
  UnitMotionPreview& p=i->second;
  CvUnit* unit=GET_PLAYER((PlayerTypes)p.owner).getUnit(p.id);
  if(!unit||unit->isDelayedDeath()||!unit->plot()){previews.battles.erase(p.id);if(p.gpu)MapUnits::clearPreview(p);p.next=0;p.path.clear();p.combatPlot=-1;p.moving=false;destroyGraphicalCopy(p.defender);destroyGraphicalCopy(p.actor);continue;}
  if(p.gpu){
   if(p.fighting){
    auto it=previews.battles.find(p.id);
    if(it!=previews.battles.end()&&it->second.follow&&(LONG)(now-it->second.finish)>=0){
     StableBattle& b=it->second;
     b.follow=false;
     CvUnit* d=GET_PLAYER((PlayerTypes)b.defenderOwner).getUnit(b.defender);
     if(!d||d->isDelayedDeath()||!d->atPlot(GC.getMap().plotByIndex(b.to))
        ||!unit->atPlot(GC.getMap().plotByIndex(b.from))||d->getDamage()!=b.defenderDamage
        ||unit->getDamage()!=b.attackerDamage)continue;
     const unsigned duration=std::max(1,GC.getMissionInfo(MISSION_MOVE_TO).getTime()*originalDll()->getMillisecsPerTurn());
     // The GPU battle ends in a held pose. Keep the same actor keys for
     // withdrawal and advance. Neither of these legs is a new order.
     if(b.exitPlot>=0&&MapUnits::previewLeg(*d,&p.defender,b.to,b.exitPlot,duration)){
      const MoveFrame retreat={b.order,b.defenderOwner,b.defender,d->getGroupID(),b.to,b.exitPlot,-1,now,true};
      previews.shown.push_back(retreat);
     }
     if(b.advance&&MapUnits::previewLeg(*unit,&p,b.from,b.to,duration)){
      const MoveFrame advance={b.order,p.owner,p.id,unit->getGroupID(),b.from,b.to,-1,GetTickCount(),false};
      previews.shown.push_back(advance);
     }
    }
    continue;
   }
   if(p.next<p.path.size()){
    const int origin=p.position;
    const unsigned duration=std::max(1,GC.getMissionInfo(MISSION_MOVE_TO).getTime()*originalDll()->getMillisecsPerTurn());
    if(!MapUnits::previewRoute(*unit,p,duration)){
     p.path.clear();p.pathMoves.clear();p.pathCosts.clear();p.orders.clear();p.next=0;p.combatPlot=-1;
     continue;
    }
    p.next=p.path.size();p.position=p.path.back();p.remaining=p.pathMoves.back();
    const DWORD start=GetTickCount();
    p.until=start+duration;
    for(unsigned j=0;j<p.path.size();++j){
     const MoveFrame step={p.orders[j],p.owner,p.id,unit->getGroupID(),j?p.path[j-1]:origin,p.path[j],
      p.path.size()==1?p.pathCosts[j]:-1,start+duration*j/p.path.size(),false};
     previews.shown.push_back(step);
    }
   }
   if(p.combatPlot>=0&&!p.fighting&&(!p.next||(LONG)(now-p.until)>=0)){
    CvUnit* defender=GET_PLAYER((PlayerTypes)p.defenderOwner).getUnit(p.defenderId);
    CvPlot* target=GC.getMap().plotByIndex(p.combatPlot);
    auto it=previews.battles.find(p.id);
    StableBattle* b=it==previews.battles.end()?NULL:&it->second;
    if(b&&(!early||worldPending||!defender||!unit->atPlot(GC.getMap().plotByIndex(b->from))
       ||unit->getDamage()!=b->attackerDamage||defender->getDamage()!=b->defenderDamage
       ||!target||target->getBestDefender(NO_PLAYER,unit->getOwner(),unit,true)!=defender))b=NULL;
    if(defender&&target&&!defender->isDelayedDeath()&&defender->atPlot(target)
       &&MapUnits::previewBattle(*unit,*defender,p,b))p.fighting=true;
    else p.combatPlot=-1;
   }
   continue;
  }
  if(!p.actor)continue;
  if(p.fighting){
   CvUnit* enemy=GET_PLAYER((PlayerTypes)p.defenderOwner).getUnit(p.defenderId);
   if(!enemy || enemy->isDelayedDeath() || !enemy->atPlot(GC.getMap().plotByIndex(p.combatPlot))){
    destroyGraphicalCopy(p.defender);p.combatPlot=-1;p.fighting=false;
   }
  }
  if(CvUnit::isRealEntity(unit->getEntity()))unit->setVisible(false);
  if(p.moving&&(LONG)(now-p.until)>=0){
   p.position=p.path[p.next];p.remaining=p.pathMoves[p.next];++p.next;p.moving=false;
  }
  if(!p.moving&&p.next<p.path.size()){
   CvPlot* next=GC.getMap().plotByIndex(p.path[p.next]);
   const int duration=std::max(1,GC.getMissionInfo(MISSION_MOVE_TO).getTime()*originalDll()->getMillisecsPerTurn());
   if(!next->isActiveVisible(false)||!next->isInViewport()){
    p.path.resize(p.next);p.pathMoves.resize(p.next);p.combatPlot=-1;continue;
   }
   p.actor->positionInputPreview(*next);p.actor->setVisible(true);
   p.actor->QueueMove(next);p.actor->ExecuteMove(duration/1000.0f,false);
   p.until=GetTickCount()+duration;p.moving=true;
  }
  if(!p.moving&&p.next==p.path.size()&&p.combatPlot>=0&&!p.fighting){
   CvUnit* defender=GET_PLAYER((PlayerTypes)p.defenderOwner).getUnit(p.defenderId);
   CvPlot* battlefield=GC.getMap().plotByIndex(p.combatPlot);
   if(!defender||!battlefield||!defender->atPlot(battlefield)||!battlefield->isActiveVisible(false)||defender->isInvisible(unit->getTeam(),false)){p.combatPlot=-1;destroyGraphicalCopy(p.defender);continue;}
   if(!p.defender)p.defender=graphicalCopy(*defender);
   if(CvUnit::isRealEntity(defender->getEntity()))defender->setVisible(false);
   CvBattleDefinition battle(battlefield,p.actor,p.defender);
   for(int side=0;side<BATTLE_UNIT_COUNT;++side){
    const BattleUnitTypes type=(BattleUnitTypes)side;
    const int damage=battle.getUnit(type)->getDamage();
    battle.setDamage(type,BATTLE_TIME_RANGED,damage);battle.setDamage(type,BATTLE_TIME_END,damage);
   }
   CvBattleRound round;round.setWaveSize(1);
   round.setNumAlive(BATTLE_UNIT_ATTACKER,p.actor->getSubUnitsAlive());round.setNumAlive(BATTLE_UNIT_DEFENDER,p.defender->getSubUnitsAlive());
   battle.addBattleRound(round);battle.setNumMeleeRounds(1);battle.setMissionTime(1.0f);
   // One exchange, without casualties. Only the actual mission can resolve it.
   p.actor->addMission(battle);p.fighting=true;
  }
 }
 // As in setXY, update sight at the start of each step. Submit the
 // first mask with the route, without forcing a second EXE frame.
 arrive(previews,GetTickCount());
}
}
