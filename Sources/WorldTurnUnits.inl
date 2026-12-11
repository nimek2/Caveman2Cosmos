#pragma once
#include "CvUnitAI.h"
#include "CvSelectionGroup.h"
#include "CvSelectionGroupAI.h"
#include "CvPlot.h"
#include "CvMap.h"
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
bool previewPlotVisible(const CvPlot& plot,int team){
 return inputPresentation()&&team==GET_PLAYER((PlayerTypes)active->owner).getTeam()
  &&active->unitPreview.visible.count(GC.getMap().plotNum(plot.getX(),plot.getY()))!=0;
}
bool previewPlotRevealed(const CvPlot& plot,int team){
 return inputPresentation()&&team==GET_PLAYER((PlayerTypes)active->owner).getTeam()
  &&active->unitPreview.revealed.count(GC.getMap().plotNum(plot.getX(),plot.getY()))!=0;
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
static void refreshPreviewFog(const std::set<int>& plots){
 for(std::set<int>::const_iterator i=plots.begin();i!=plots.end();++i){
  CvPlot* plot=GC.getMap().plotByIndex(*i);
  if(plot){plot->updateFog(false);plot->updateVisibility();plot->updateMinimapColor();}
 }
}
void clearUnitPresentation(){
 if(!active)return;
 UnitPreviews& previews=active->unitPreview;
 for(UnitPreviews::Units::iterator i=previews.units.begin();i!=previews.units.end();++i){
  UnitMotionPreview& p=i->second;
  destroyGraphicalCopy(p.defender);destroyGraphicalCopy(p.actor);
  CvUnit* unit=GET_PLAYER((PlayerTypes)p.owner).getUnit(p.id);
  if(unit&&CvUnit::isRealEntity(unit->getEntity()))
   unit->setVisible(unit->plot()->isActiveVisible(false)&&!unit->isInvisible(GC.getGame().getActiveTeam(),true));
  if(p.defenderOwner>=0){
   CvUnit* defender=GET_PLAYER((PlayerTypes)p.defenderOwner).getUnit(p.defenderId);
   if(defender&&CvUnit::isRealEntity(defender->getEntity()))
    defender->setVisible(defender->plot()->isActiveVisible(false)&&!defender->isInvisible(GC.getGame().getActiveTeam(),true));
  }
 }
 previews.units.clear();std::set<int> plots;plots.swap(previews.revealed);previews.visible.clear();
 refreshPreviewFog(plots);
}
// A private, read-only shortest-path search. Never reuse/reset the worker's
// path generator: it may be parked with iterators into its current path.
static bool previewPath(const CvUnit& unit,int from,int to,std::vector<int>& path){
 CvMap& map=GC.getMap();const int count=map.numPlots();
 std::vector<int> distance(count,MAX_INT),parent(count,-1);
 typedef std::pair<int,int> Node;
 std::priority_queue<Node,std::vector<Node>,std::greater<Node> > open;
 distance[from]=0;open.push(Node(0,from));
 while(!open.empty()){
  const Node node=open.top();open.pop();if(node.first!=distance[node.second])continue;
  if(node.second==to)break;
  CvPlot* current=map.plotByIndex(node.second);
  for(int direction=0;direction<NUM_DIRECTION_TYPES;++direction){
   CvPlot* next=plotDirection(current->getX(),current->getY(),(DirectionTypes)direction);
   if(!next)continue;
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
bool previewUnitMessage(CvMessageData* message){
 if(message->getType()!=GAMEMESSAGE_PUSH_MISSION)return false;
 const CvNetPushMission& command=*static_cast<CvNetPushMission*>(message);
 if(command.planningMission()!=MISSION_MOVE_TO||command.planningPlayer()!=active->owner)return true;
 CvUnit* unit=GET_PLAYER(command.planningPlayer()).getUnit(command.planningUnit());
 CvPlot* target=GC.getMap().plot(command.planningX(),command.planningY());
 if(!unit||!target||!unit->getGroup()||unit->isCargo()||unit->getDomainType()==DOMAIN_AIR)return true;
 UnitPreviews& previews=active->unitPreview;
 const std::pair<int,int> key(unit->getOwner(),unit->getID());
 UnitPreviews::Units::iterator existing=previews.units.find(key);
 UnitMotionPreview initial;
 if(existing==previews.units.end()){
  initial.owner=unit->getOwner();initial.id=unit->getID();
  initial.position=GC.getMap().plotNum(unit->getX(),unit->getY());initial.remaining=unit->maxMoves();
 }
 UnitMotionPreview& state=existing==previews.units.end()?initial:existing->second;
 if(state.combatPlot>=0)return true; // A fight has no speculative winner or onward path.
 const bool append=command.planningShift()&&state.next<state.path.size();
 const int from=append?state.path.back():state.position;
 int remaining=append?state.pathMoves.back():state.remaining;
 std::vector<int> path;
 const int destination=GC.getMap().plotNum(target->getX(),target->getY());
 if(from==destination||remaining<=0||!previewPath(*unit,from,destination,path))return true;
 if(existing==previews.units.end()){
  initial.actor=graphicalCopy(*unit);
  previews.units.insert(std::make_pair(key,initial));
 }
 UnitMotionPreview& p=previews.units.find(key)->second;
 if(!append){
  originalDll()->getEntityIFace()->StopAnimation(p.actor->getEntity());
  p.actor->positionInputPreview(*GC.getMap().plotByIndex(p.position));p.actor->SetPosition(p.actor->plot());
  p.path.clear();p.pathMoves.clear();p.next=0;p.moving=false;
 }
 CvPlot* previous=GC.getMap().plotByIndex(from);
 for(unsigned i=0;i<path.size()&&remaining>0;++i){
  CvPlot* next=GC.getMap().plotByIndex(path[i]);
  if(next->isVisibleEnemyUnit(unit)){
   CvUnit* defender=next->getBestDefender(NO_PLAYER,unit->getOwner(),unit,true);
   if(defender){p.combatPlot=path[i];p.defenderOwner=defender->getOwner();p.defenderId=defender->getID();}
   break;
  }
  remaining=std::max(0,remaining-next->movementCost(unit,previous));
  p.path.push_back(path[i]);p.pathMoves.push_back(remaining);previous=next;
 }
 return true;
}
void advanceUnitPresentation(){
 UnitPreviews& previews=active->unitPreview;const DWORD now=GetTickCount();
 std::set<int> changed=previews.visible;previews.visible.clear();
 for(UnitPreviews::Units::iterator i=previews.units.begin();i!=previews.units.end();++i){
  UnitMotionPreview& p=i->second;
  CvUnit* unit=GET_PLAYER((PlayerTypes)p.owner).getUnit(p.id);
  if(!unit){p.path.clear();p.combatPlot=-1;p.moving=false;destroyGraphicalCopy(p.defender);destroyGraphicalCopy(p.actor);continue;}
  if(!p.actor)continue;
  if(CvUnit::isRealEntity(unit->getEntity()))unit->setVisible(false);
  if(p.moving&&(LONG)(now-p.until)>=0){
   p.position=p.path[p.next];p.remaining=p.pathMoves[p.next];++p.next;p.moving=false;
  }
  // Match setXY: make the logical destination visible before the renderer
  // starts its transition. Updating fog after QueueMove lets the EXE hide
  // the moving entity at the previous sight boundary.
  CvPlot* position=!p.moving&&p.next<p.path.size()?GC.getMap().plotByIndex(p.path[p.next]):p.actor->plot();
  std::set<int> sight;
  const int range=unit->visibilityRange(position);
  for(int dx=-range;dx<=range;++dx)for(int dy=-range;dy<=range;++dy){
   CvPlot* plot=plotXY(position->getX(),position->getY(),dx,dy);
   if(plot&&position->canSeePlot(plot,unit->getTeam())){
    const int index=GC.getMap().plotNum(plot->getX(),plot->getY());previews.visible.insert(index);previews.revealed.insert(index);changed.insert(index);sight.insert(index);
   }
  }
  if(!p.moving&&p.next<p.path.size()){
   CvPlot* next=GC.getMap().plotByIndex(p.path[p.next]);
   const int duration=std::max(getenv("FLUID_UNIT_DEMO")?4500:1,GC.getMissionInfo(MISSION_MOVE_TO).getTime()*originalDll()->getMillisecsPerTurn());
   p.actor->positionInputPreview(*next);refreshPreviewFog(sight);p.actor->setVisible(true);
   if(!next->isActiveVisible(false))throw std::runtime_error("Graphical move target not visible before QueueMove");
   p.actor->QueueMove(next);p.actor->ExecuteMove(duration/1000.0f,false);
   p.until=GetTickCount()+duration;p.moving=true;
  }
  if(!p.moving&&p.next==p.path.size()&&p.combatPlot>=0&&(!p.fighting||(LONG)(now-p.until)>=0)){
   CvUnit* defender=GET_PLAYER((PlayerTypes)p.defenderOwner).getUnit(p.defenderId);
   CvPlot* battlefield=GC.getMap().plotByIndex(p.combatPlot);
   if(!defender||!battlefield||!defender->atPlot(battlefield)){p.combatPlot=-1;destroyGraphicalCopy(p.defender);continue;}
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
   p.actor->addMission(battle);p.until=GetTickCount()+1000;p.fighting=true;
  }
 }
 refreshPreviewFog(changed);
}
}
