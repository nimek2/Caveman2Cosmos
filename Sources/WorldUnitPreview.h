#pragma once
#include <map>
#include <vector>
#include <utility>
class CvUnit;
class CvMessageData;
namespace WorldTurn {
// Only graphical copies belong here. No unit is registered in a player, plot
// or group, and the simulation never reads these positions or exploration.
struct UnitMotionPreview {
 CvUnit* actor;CvUnit* defender;
 int owner,id,position,remaining,combatPlot,defenderOwner,defenderId;
 std::vector<int> path,pathMoves;unsigned next;unsigned long until;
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
 DWORD finish;
 int rounds;
 bool confirmed;
 StableBattle():order(NULL),attackerEnd(0),defenderEnd(0),leaves(false),finish(0),rounds(0),confirmed(false){}
};
struct UnitPreviews {
 typedef std::map<std::pair<int,int>,UnitMotionPreview> Units;
 Units units;
 std::map<int,StableBattle> battles;
 // A published move to the same tile must not start a second animation.
 std::map<std::pair<int,int>,int> shown;
 // Group IDs, never pointers into a simulation that resumes between frames.
 std::vector<int> cycle;
 int cycleX,cycleY;
 bool enabled;
 DWORD nextFrame;
 UnitPreviews():cycleX(0),cycleY(0),enabled(false),nextFrame(0){}
 bool animating()const{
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
