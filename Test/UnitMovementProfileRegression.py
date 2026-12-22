"""Run production profile interning, stack invalidation and cost selection."""
from NativeRegression import ROOT, compile_and_run, function

def src(name):
    return (ROOT/'Sources'/name).read_text(encoding='latin1')

unit, info, group, path = map(src, ('CvUnit.cpp','CvUnitInfo.cpp','CvSelectionGroup.cpp','CvGameCoreUtils.cpp'))
code = r"""
#include <cassert>
#include <cstdio>
#include <map>
#include "UnitMovementProfile.h"
#include "PathMovementProfile.h"
#define foreach_(item, items) for (item : items)
#define FASSERT_NOT_NEGATIVE(v) assert((v)>=0)
#define FASSERT_BOUNDS(l,h,v) assert((v)>=(l) && (v)<(h))
typedef int TerrainTypes, FeatureTypes;
enum { NO_PLAYER=-1 };
struct Game {
 int getNumTerrainInfos()const{return 5;}
 int getNumFeatureInfos()const{return 3;}
 int getNumRouteInfos()const{return 2;}
 int getCurrentMap()const{return 0;}
 Game& getGame(){return *this;}
} GC;
struct CvUnitInfo {
 mutable const UnitMovementProfile* m_baseMovementProfile=NULL;
 int domain=0, moves=1, coast=-1, tech=-1;
 std::vector<int> maps;
 int getDomainType()const{return domain;}
 int getMoves()const{return moves;}
 bool isFlatMovementCost()const{return false;}
 bool isCanMoveAllTerrain()const{return false;}
 bool isIgnoreTerrainCost()const{return false;}
 bool isCanMoveImpassable()const{return false;}
 bool isFliesToMove()const{return false;}
 bool isIgnoreZoneofControl()const{return false;}
 bool isIgnoreNoEntryLevel()const{return false;}
 bool isNoNonOwnedEntry()const{return false;}
 bool isNoRevealMap()const{return false;}
 bool isTerrainImpassableType(int i)const{return i==coast;}
 int getTerrainPassableTech(int i)const{return i==coast?tech:-1;}
 bool isFeatureImpassableType(int)const{return false;}
 int getFeaturePassableTech(int)const{return -1;}
 bool getPassableRouteNeeded(int)const{return false;}
 const std::vector<int>& getMapCategories()const{return maps;}
 const UnitMovementProfile* baseMovementProfile() const;
};
struct CachedPathGenerator {
 int resets=0, clears=0;
 CachedPathGenerator* get(){return this;}
 void reset(){++resets;}
 void clear(){++clears;}
};
struct Slot { CachedPathGenerator cache; CachedPathGenerator* get(){return &cache;} } m_cachedPathGenerators[1];
struct CvSelectionGroup {
 std::vector<CvUnit*> members;
 mutable int scans=0;
 int getNumUnits()const{return (int)members.size();}
 const CvUnit* getHeadUnit()const{return members.front();}
 const std::vector<CvUnit*>& units()const{++scans;return members;}
 const UnitMovementProfile* uniformMovementProfile()const;
 void invalidateMovementProfile()const;
};
const CvSelectionGroup* m_pCachedMovementGroup=NULL;
struct TerrainKeyedInfo {int m_iTerrainDoubleMoveCount=0;};
struct FeatureKeyedInfo {int m_iFeatureDoubleMoveCount=0;};
struct CvUnit {
 const CvUnitInfo* m_pUnitInfo;
 mutable const UnitMovementProfile* m_movementProfile=NULL;
 CvSelectionGroup* group=NULL;
 int m_iExtraMoves=0,m_iExtraMoveDiscount=0,m_iMaxMoveCacheTurn=0,m_iRiverMoveIgnoreCount=0;
 int leaderDiscount=0,owner=0,m_iIgnoreZoneofControlCount=0;
 bool hostile=false,fight=true,hidden=false,commodore=false;
 int getDomainType()const{return commodore?0:m_pUnitInfo->domain;}
 std::map<int,TerrainKeyedInfo> m_terrainKeyedInfo;
 std::map<int,FeatureKeyedInfo> m_featureKeyedInfo;
 int getOwner()const{return owner;}
 bool canMoveAllTerrain()const{return false;}
 bool isHuman()const{return human;}
 int getTeam()const{return owner;}
 bool human=false;
 bool isInGroup()const{return group!=NULL;}
 CvSelectionGroup* getGroup()const{return group;}
 int baseMoves()const{return m_pUnitInfo->moves+m_iExtraMoves;}
 int getExtraMoveDiscount()const{return m_iExtraMoveDiscount+leaderDiscount;}
 bool isAlwaysHostile(void*)const{return hostile;}
 bool isHiddenNationality()const{return hidden;}
 bool canFight()const{return fight;}
 bool canAttack()const{return fight;}
 bool noDefensiveBonus()const{return false;}
 bool canFliesToMove()const{return false;}
 bool canIgnoreZoneofControl()const{return m_iIgnoreZoneofControlCount>0;}
 bool canIgnoreNoEntryLevel()const{return false;}
 bool isCanMovePeaks()const{return false;}
 bool isCanLeadThroughPeaks()const{return false;}
 bool isHillsDoubleMove()const{return false;}
 bool isRiverMoveIgnore()const{return m_iRiverMoveIgnoreCount>0;}
 int getRiverMoveIgnoreCount()const{return m_iRiverMoveIgnoreCount;}
 int getAmphibCount()const{return 0;}
 int getRiverCount()const{return 0;}
 TerrainKeyedInfo* findOrCreateTerrainKeyedInfo(int i){return &m_terrainKeyedInfo[i];}
 FeatureKeyedInfo* findOrCreateFeatureKeyedInfo(int i){return &m_featureKeyedInfo[i];}
 void invalidateMovementProfile();
 const UnitMovementProfile* movementProfile()const;
 bool hasSamePathCostTraits(const CvUnit&) const;
 void changeExtraMoveDiscount(int);
 void changeExtraMoves(int);
 void changeTerrainDoubleMoveCount(int,int);
 void changeFeatureDoubleMoveCount(int,int);
 void changeRiverMoveIgnoreCount(int);
 void changeIgnoreZoneofControlCount(int);
};
"""
code += function(info,'const UnitMovementProfile* CvUnitInfo::baseMovementProfile(')
code += group[group.index('namespace\n{',group.index('CvPlot* CvSelectionGroup::getPathFirstPlot(')):
              group.index('const CvPath& CvSelectionGroup::getPath()')]
for method in ('void CvUnit::invalidateMovementProfile(', 'const UnitMovementProfile* CvUnit::movementProfile(',
               'bool CvUnit::hasSamePathCostTraits(', 'void CvUnit::changeExtraMoves(',
               'void CvUnit::changeExtraMoveDiscount(', 'void CvUnit::changeRiverMoveIgnoreCount(',
               'void CvUnit::changeTerrainDoubleMoveCount(', 'void CvUnit::changeFeatureDoubleMoveCount(',
               'void CvUnit::changeIgnoreZoneofControlCount('):
    code += '\n'+function(unit, method)
code += '\n'+function(path,'void PathMovementProfile::collectCostEntries(')
code += r"""
enum {NO_ROUTE=-1, NO_TEAM=-1, DOMAIN_LAND=0};
namespace PeacekeepingMissions {bool active=false;bool enabled(){return active;}}
struct Team {bool bridge=false;bool isBridgeBuilding()const{return bridge;}} team;
#define GET_TEAM(owner) team
int directionXY(const CvPlot*,const CvPlot*){return 0;}
struct CvPlot {
 int rail=NO_ROUTE,road=NO_ROUTE,host=0,terrain=0,feature=0;
 bool water=false,river=false,hills=false,peak=false;
 mutable int calls=0;
 int getRailRouteType()const{return rail;}
 int getRoadRouteType()const{return road;}
 int getTeam()const{return host;}
 bool isWater()const{return water;}
 bool isValidDomainForLocation(const CvUnit& u)const{return u.getDomainType()==water;}
 bool isValidDomainForAction(const CvUnit& u)const{return u.getDomainType()==water;}
 bool isRiverCrossing(int)const{return river;}
 bool isHills()const{return hills;}
 bool isPeak()const{return peak;}
 int getTerrainType()const{return terrain;}
 int getFeatureType()const{return feature;}
 int movementCost(const CvUnit* u,const CvPlot* from)const{
  ++calls;
  if(!isValidDomainForAction(*u))return 100;
  if(water)return std::max(90,100*(1-u->getExtraMoveDiscount()));
  if(from->road>=0 && road>=0 && (!from->river || team.bridge))return 8*u->baseMoves();
  return 80-u->getExtraMoveDiscount()+terrain+feature+5*hills+10*peak+15*from->river+(rail>=0?host:0);
 }
};
"""
code += function(path,'PathMovementProfile::Step* PathMovementProfile::findStep(')
code += '\n'+function(path,'PathMovementProfile::Cost PathMovementProfile::stepCost(')
code += r"""
int edgeCalls(PathMovementProfile* profile,int rail,int host,int expectedLeft) {
 CvPlot tile;tile.rail=rail;tile.host=host;
 const PathMovementProfile::Cost v=profile->stepCost(tile,tile);
 assert(v.freshLeft==expectedLeft);
 return tile.calls;
}
int main(){
 CvUnitInfo infantry,archer,ship,coastal,late;
 ship.domain=coastal.domain=late.domain=1;
 late.coast=coastal.coast=3;late.tech=4;
 const UnitMovementProfile* base=infantry.baseMovementProfile();
 assert(base==archer.baseMovementProfile());
 assert(ship.baseMovementProfile()!=base && ship.baseMovementProfile()!=coastal.baseMovementProfile());
 assert(late.baseMovementProfile()!=coastal.baseMovementProfile());
 CvUnit admiral;admiral.m_pUnitInfo=&ship;
 assert(admiral.movementProfile()->domain==1);
 admiral.commodore=true;admiral.invalidateMovementProfile();
 assert(admiral.movementProfile()->domain==0);
 CvSelectionGroup g;
 CvUnit army[100];
 PathMovementProfile costs;
 for(int i=0;i<100;++i){
  army[i].m_pUnitInfo=i%2?&archer:&infantry;
  army[i].group=&g;g.members.push_back(&army[i]);costs.add(&army[i],100);
 }
 costs.finish(false);costs.collectCostEntries();
 assert(costs.entries().size()==100 && costs.costEntries().size()==1);
 assert(edgeCalls(&costs,NO_ROUTE,0,20)==1);
 assert(edgeCalls(&costs,1,0,20)==1);
 assert(edgeCalls(&costs,NO_ROUTE,1,20)==0);
 assert(edgeCalls(&costs,1,1,19)==1);
 assert(edgeCalls(&costs,1,1,19)==0);
 PeacekeepingMissions::active=true;
 assert(edgeCalls(&costs,1,1,19)==100);
 PeacekeepingMissions::active=false;
 army[1].hostile=true;
 PathMovementProfile special;
 for(int i=0;i<100;++i)special.add(&army[i],100);
 special.finish(true);special.collectCostEntries();
 assert(edgeCalls(&special,1,0,20)==100);
 army[1].hostile=false;
 for(int i=0;i<1000;++i)assert(g.uniformMovementProfile()==base);
 assert(g.scans==1);
 CvUnit& a=army[0]; CvUnit& b=army[1];
 m_pCachedMovementGroup=&g;
 a.changeExtraMoveDiscount(1);
 assert(!m_pCachedMovementGroup && m_cachedPathGenerators[0].cache.resets==1 && m_cachedPathGenerators[0].cache.clears==1);
 assert(!g.uniformMovementProfile() && g.scans==2);
 const UnitMovementProfile* fast=a.movementProfile();
 assert(fast!=base);
 b.changeExtraMoveDiscount(1);assert(b.movementProfile()==fast);
 b.changeTerrainDoubleMoveCount(1,1);a.changeFeatureDoubleMoveCount(1,1);
 assert(a.movementProfile()!=b.movementProfile());
 a.changeFeatureDoubleMoveCount(1,-1);b.changeTerrainDoubleMoveCount(1,-1);
 assert(a.movementProfile()==fast && b.movementProfile()==fast);
 a.changeExtraMoveDiscount(-1);b.changeExtraMoveDiscount(-1);
 assert(g.uniformMovementProfile()==base);
 a.changeIgnoreZoneofControlCount(1);assert(!g.uniformMovementProfile());a.changeIgnoreZoneofControlCount(-1);
 a.changeRiverMoveIgnoreCount(1);assert(!g.uniformMovementProfile());a.changeRiverMoveIgnoreCount(-1);
 b.changeExtraMoves(1);assert(!g.uniformMovementProfile());b.changeExtraMoves(-1);
 assert(g.uniformMovementProfile()==base);
 b.leaderDiscount=1;assert(!a.hasSamePathCostTraits(b));b.leaderDiscount=0;
 b.fight=false;assert(!a.hasSamePathCostTraits(b));b.fight=true;
 b.hidden=true;assert(!a.hasSamePathCostTraits(b));b.hidden=false;
 b.owner=1;assert(!a.hasSamePathCostTraits(b));b.owner=0;
 PathMovementProfile mix;
 for(int i=0;i<100;++i){
  army[i].changeExtraMoves(i%3);mix.add(&army[i],100*(1+i%3));
 }
 mix.finish(false);mix.collectCostEntries();
 assert(mix.costEntries().size()==3 && mix.minimum()==100);
 assert(edgeCalls(&mix,NO_ROUTE,0,20)==3);
 assert(edgeCalls(&mix,NO_ROUTE,0,20)==0);
 CvPlot tile;tile.road=1;
 const PathMovementProfile::Cost road=mix.stepCost(tile,tile);
 assert(road.least==8 && road.most==24 && road.freshLeft==92 && tile.calls==3);
 tile.terrain=2;tile.feature=1;tile.hills=true;
 assert(mix.stepCost(tile,tile).freshLeft==92 && tile.calls==3);
 tile.river=true;
 assert(mix.stepCost(tile,tile).freshLeft==0 && tile.calls==6);
 tile.river=false;tile.road=NO_ROUTE;tile.hills=false;
 assert(mix.stepCost(tile,tile).freshLeft==17);
 tile.terrain+=16; // Same cache slot, different terrain.
 assert(mix.stepCost(tile,tile).freshLeft==1);
 tile.water=true;
 assert(mix.stepCost(tile,tile).freshLeft==0);
 tile.water=false;tile.peak=true;
 assert(mix.stepCost(tile,tile).freshLeft==0);
 tile.peak=false;tile.terrain=0;tile.feature=0;tile.calls=0;
 PathMovementProfile solo;
 solo.add(&army[0],100);solo.finish(false);
 assert(solo.stepCost(tile,tile).freshLeft==20 && tile.calls==1);
 assert(solo.stepCost(tile,tile).freshLeft==20 && tile.calls==1);
 PathMovementProfile human;
 army[0].human=true;human.add(&army[0],100);human.finish(false);
 assert(human.stepCost(tile,tile).freshLeft==20 && tile.calls==2);
 assert(human.stepCost(tile,tile).freshLeft==20 && tile.calls==3);
 army[0].human=false;
 // Snofru T844: same ship type, distinct maxima and discounts.
 CvUnit vessels[2];PathMovementProfile fleet;
 for(int i=0;i<2;++i){
  vessels[i].m_pUnitInfo=&ship;
  vessels[i].changeExtraMoves(i==0?12:9);
  vessels[i].changeExtraMoveDiscount(i==0?1:0);
  fleet.add(&vessels[i],100*vessels[i].baseMoves());
 }
 fleet.finish(false);fleet.collectCostEntries();
 CvPlot sea;sea.water=true;
 const PathMovementProfile::Cost crossing=fleet.stepCost(sea,sea);
 assert(crossing.least==90 && crossing.most==100 && crossing.freshLeft==900);
 assert(1000-fleet.stepCost(sea,sea).most==900 && sea.calls==2);
 PathMovementProfile many;
 for(int i=0;i<100;++i){
  army[i].changeExtraMoveDiscount(i);many.add(&army[i],100);
 }
 many.collectCostEntries();assert(many.costEntries().size()==100);
 assert(army[0].movementProfile()==base);
 puts("PASS base and lazy variants, live modifiers, membership, 100 entries -> 1/3/100 representatives, reused step costs, fresh turns, rail, terrain collisions, 1000 uniform lookups -> 1 scan");
}
"""
for signature in ('bool CvSelectionGroup::addUnit(', 'CLLNode<IDInfo>* CvSelectionGroup::deleteUnitNode(',
                  'void CvSelectionGroup::uninit('):
    assert 'invalidateMovementProfile();' in function(group,signature)
assert 'baseMovementProfile();' in function(info,'void CvUnitInfo::doPostLoadCaching(')
assert 'm_movementProfile = NULL;' in function(unit,'void CvUnit::read(')
for arch in ('x86','x64'):
    compile_and_run(code,'movement_profiles_'+arch,arch)
