#pragma once
#include <map>
#include <vector>
#include <utility>
class CvUnit;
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
struct UnitPreviews {
 typedef std::map<std::pair<int,int>,UnitMotionPreview> Units;
 Units units;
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
