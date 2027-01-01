#pragma once
#include <map>
#include <vector>
#include <utility>
class CvUnit;
class CvPlot;
class CvMessageData;
namespace WorldTurn {
// Only graphical copies belong here. No unit is registered in a player, plot
// or group, and the simulation never reads these positions or exploration.
struct UnitMotionPreview {
 CvUnit* actor;CvUnit* defender;
 int owner,id,position,remaining,combatPlot,defenderOwner,defenderId;
 std::vector<const CvMessageData*> orders;
 std::vector<int> path,pathMoves,pathCosts;unsigned next;unsigned long until;
 bool moving,fighting,gpu;
 UnitMotionPreview():actor(NULL),defender(NULL),owner(-1),id(-1),position(-1),remaining(0),combatPlot(-1),defenderOwner(-1),defenderId(-1),next(0),until(0),moving(false),fighting(false),gpu(false){}
};
// A short-lived reservation only for a visible, adjacent human attack.
// The order is owned by the FIFO. No simulation unit or plot carries a flag.
struct CombatPlan;
struct StableBattle {
 const CvMessageData* order;
 int defenderOwner,defender,from,to,attackerDamage,defenderDamage;
 bst::shared_ptr<CombatPlan> plan;
 int attackerEnd,defenderEnd;
 bool leaves;
 int exitPlot;
 bool follow,advance;
 DWORD finish;
 int rounds;
 bool confirmed;
 StableBattle():order(NULL),attackerEnd(0),defenderEnd(0),leaves(false),exitPlot(-1),follow(false),advance(false),finish(0),rounds(0),confirmed(false){}
};
// Retain the submitted legs independently of the animation handles. A
// position alone cannot distinguish a second order or a replaced route.
struct MoveFrame {
 const CvMessageData* order;
 int owner,id,group,from,to,cost;
 DWORD arrival;
 bool applied;
};
// Match the exact battery member and target when the FIFO is published.
struct BombardFrame {
 const CvMessageData* order;
 int group,from,to;
};
bool previewedBombard(const CvUnit& unit,const CvPlot* target);
// Copied UI values, never pointers into the command FIFO or live groups.
struct ActionPreview {
 ActivityTypes activity;
 MissionTypes sleep;
 BuildTypes build;
 bool temporary;
};
const ActionPreview* plannedAction(int owner,int unit);
int reservedEspionage(int team,int target);
struct UnitPreviews {
 std::map<int,ActionPreview> actions;
 std::map<int,BombardFrame> bombardments;
 typedef std::map<std::pair<int,int>,UnitMotionPreview> Units;
 Units units;
 std::map<int,StableBattle> battles;
 // A published move to the same tile must not start a second animation.
 std::vector<MoveFrame> shown;
 // Private observer counts, only for tiles touched by a human move.
 std::map<int,int> sight;
 // Group IDs, never pointers into a simulation that resumes between frames.
 std::vector<int> cycle;
 int cycleX,cycleY;
 bool enabled;
 DWORD nextFrame;
 UnitPreviews():cycleX(0),cycleY(0),enabled(false),nextFrame(0){}
 bool animating()const{
  const DWORD now=GetTickCount();
  for(const auto& step:shown)if(!step.applied&&(LONG)(now-step.arrival)>=0)return true;
  for(const auto& item:battles)if(item.second.follow&&(LONG)(now-item.second.finish)>=0)return true;
  for(Units::const_iterator i=units.begin();i!=units.end();++i)
  {
   const UnitMotionPreview& p=i->second;
   if(p.gpu){
    // A complete route runs on the renderer's clock. Only a following
    // battle needs another submission once the approach has finished.
    if(p.combatPlot>=0&&!p.fighting&&(!p.next||(LONG)(GetTickCount()-p.until)>=0))return true;
   }else if(p.moving||p.next<p.path.size()||(p.combatPlot>=0&&!p.fighting))return true;
  }
  return false;
 }
};
}
