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
 bool moving,fighting;
 UnitMotionPreview():actor(NULL),defender(NULL),owner(-1),id(-1),position(-1),remaining(0),combatPlot(-1),defenderOwner(-1),defenderId(-1),next(0),until(0),moving(false),fighting(false){}
};
struct UnitPreviews {
 typedef std::map<std::pair<int,int>,UnitMotionPreview> Units;
 Units units;
 // Group IDs, never pointers into a simulation that resumes between frames.
 std::vector<int> cycle;
 int cycleX,cycleY;
 bool enabled;
 DWORD nextFrame;
 UnitPreviews():cycleX(0),cycleY(0),enabled(false),nextFrame(0){}
 bool animating()const{
  for(Units::const_iterator i=units.begin();i!=units.end();++i)
   if(i->second.moving||i->second.next<i->second.path.size()||(i->second.combatPlot>=0&&!i->second.fighting))return true;
  return false;
 }
};
}
