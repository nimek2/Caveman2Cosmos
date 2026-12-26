#pragma once
#include <map>
#include <set>
#include <utility>
// Presentation-only values. Never expose these to world simulation/RPC reads.
namespace WorldTurn {
struct PromotionPreview {std::set<int> promotions;int levels;PromotionPreview():levels(0){}};
class InputPreview {
 typedef std::pair<int,int> UnitKey;
 std::map<UnitKey,PromotionPreview> units;
public:
 bool add(int owner,int unit,int promotion,bool level){PromotionPreview& p=units[UnitKey(owner,unit)];if(!p.promotions.insert(promotion).second)return false;if(level)++p.levels;return true;}
 bool has(int owner,int unit,int promotion)const{std::map<UnitKey,PromotionPreview>::const_iterator i=units.find(UnitKey(owner,unit));return i!=units.end()&&i->second.promotions.count(promotion)!=0;}
 int levels(int owner,int unit)const{std::map<UnitKey,PromotionPreview>::const_iterator i=units.find(UnitKey(owner,unit));return i==units.end()?0:i->second.levels;}
 int retrains(int owner,int unit)const{std::map<UnitKey,PromotionPreview>::const_iterator i=units.find(UnitKey(owner,unit));return i==units.end()?0:(int)i->second.promotions.size()-i->second.levels;}
 // Commands for each unit commit in order, spending retrains before levels.
 void consume(int owner,int unit,int promotion){
  std::map<UnitKey,PromotionPreview>::iterator i=units.find(UnitKey(owner,unit));
  if(i==units.end() || !i->second.promotions.erase(promotion))return;
  if(i->second.promotions.empty())units.erase(i);
  else if(i->second.levels>(int)i->second.promotions.size())--i->second.levels;
 }
 void clear(){units.clear();}
};
}
