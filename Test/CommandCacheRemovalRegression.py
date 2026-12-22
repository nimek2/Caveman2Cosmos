"""Exercise actual role setters and cache lookups after commander removal."""
from NativeRegression import ROOT, function, compile_and_run

source = (ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
production = '\n'.join(function(source, signature) for signature in (
    'void CvUnit::setCommander(bool bNewVal)',
    'void CvUnit::setCommodore(bool bNewVal)',
    'CvUnit* CvUnit::getCommander() const',
    'CvUnit* CvUnit::getCommodore() const',
    'CvUnit* CvUnit::getLastCommander() const',
    'CvUnit* CvUnit::getLastCommodore() const'))

fixture = r'''
#include <cassert>
#include <cstdio>
#include <vector>
#define PROFILE_EXTRA_FUNC()
#define foreach_(item, collection) for (item : collection)
typedef int UnitCombatTypes;
enum { DOMAIN_LAND, DOMAIN_SEA, GAMEOPTION_UNIT_GREAT_COMMANDERS,
       GAMEOPTION_UNIT_GREAT_COMMODORES };
int s_iCommanderEpoch=31, s_iCommodoreEpoch=47;
struct Rule { int quality; int getQualityBase() const { return quality; } };
struct Game { int getGameTurn() const { return 10; }
 bool isOption(int) const { return true; } };
struct Globals { Game game; Rule rule;
 Game& getGame() { return game; }
 const Rule& getUnitCombatInfo(int id) { rule.quality=id==0?0:-11; return rule; }
} GC;
struct Info { int points; std::vector<int> tags;
 Info():points(2) { tags.push_back(0); tags.push_back(1); }
 const std::vector<int>& getSubCombatTypes() const { return tags; }
};
struct CvUnit;
struct Comp { static int live; int points;
 Comp(CvUnit*, const Info* info):points(info->points) { ++live; }
 ~Comp() { --live; }
 bool isReady() const { return points>0; }
};
int Comp::live=0;
typedef Comp UnitCompCommander;
typedef Comp UnitCompCommodore;
struct Plot { int adds, removes;
 Plot():adds(0),removes(0) {}
 void countCommander(bool add, const CvUnit*) {
  if(add)++adds;else ++removes; ++s_iCommanderEpoch;
 }
 void countCommodore(bool add, const CvUnit*) {
  if(add)++adds;else ++removes; ++s_iCommodoreEpoch;
 }
};
struct Player { CvUnit* unit; int lists;
 Player():unit(0),lists(0) {}
 CvUnit* getUnit(int id) const { return id==13?unit:0; }
 void listCommander(bool, CvUnit*) { ++lists; }
 void listCommodore(bool, CvUnit*) { ++lists; }
} player;
#define GET_PLAYER(owner) player
struct CvUnit {
 int m_iMaxMoveCacheTurn=10, profileChanges=0;
 void invalidateMovementProfile(){++profileChanges;}
 Info info; const Info* m_pUnitInfo; Comp* m_commander; Comp* m_commodore;
 Plot tile; int domain, changes; bool dead; mutable int slow;
 mutable CvUnit *m_pCommanderCache, *m_pCommodoreCache;
 mutable int m_iCommanderID,m_iCommodoreID;
 mutable int m_iCommanderCacheX,m_iCommanderCacheY,m_iCommanderCacheEpoch,m_iCommanderCacheTurn;
 mutable int m_iCommodoreCacheX,m_iCommodoreCacheY,m_iCommodoreCacheEpoch,m_iCommodoreCacheTurn;
 CvUnit():m_pUnitInfo(&info),m_commander(0),m_commodore(0),domain(DOMAIN_LAND),changes(0),dead(false),slow(0),
  m_pCommanderCache(0),m_pCommodoreCache(0),m_iCommanderID(13),m_iCommodoreID(13),
  m_iCommanderCacheX(2),m_iCommanderCacheY(3),m_iCommanderCacheEpoch(s_iCommanderEpoch),m_iCommanderCacheTurn(10),
  m_iCommodoreCacheX(2),m_iCommodoreCacheY(3),m_iCommodoreCacheEpoch(s_iCommodoreEpoch),m_iCommodoreCacheTurn(10) {}
 ~CvUnit() { delete m_commander; delete m_commodore; }
 int getX() const { return 2; } int getY() const { return 3; }
 int getOwner() const { return 0; } int getDomainType() const { return domain; }
 bool isDelayedDeath() const { return dead; }
 bool isCommander() const { return m_commander!=0; }
 bool isCommodore() const { return m_commodore!=0; }
 bool isCommanderReady() const { return m_commander&&m_commander->isReady(); }
 bool isCommodoreReady() const { return m_commodore&&m_commodore->isReady(); }
 void setHasUnitCombat(int id, bool on) { assert(id==0&&!on); ++changes; }
 Plot* plot() { return &tile; }
 void setCommander(bool); void setCommodore(bool);
 CvUnit* getCommander() const; CvUnit* getCommodore() const;
 CvUnit* getLastCommander() const; CvUnit* getLastCommodore() const;
 CvUnit* getCommanderSlow() const { ++slow; return 0; }
 CvUnit* getCommodoreSlow() const { ++slow; return 0; }
};
PRODUCTION
int epoch(int kind) { return kind?s_iCommodoreEpoch:s_iCommanderEpoch; }
void setRole(CvUnit& unit,int kind,bool value) {
 if(kind)unit.setCommodore(value);else unit.setCommander(value);
}
int main() {
 int failures=0,cases=0;
 for(int kind=0;kind<2;++kind)for(int points=0;points<=2;points+=2)
 for(int negative=0;negative<2;++negative)for(int erased=0;erased<2;++erased) {
  assert(Comp::live==0);player=Player();
  CvUnit leader, follower;leader.domain=kind?DOMAIN_SEA:DOMAIN_LAND;
  leader.info.points=points;
  if(kind)leader.m_commodore=new Comp(&leader,&leader.info);
  else leader.m_commander=new Comp(&leader,&leader.info);
  player.unit=&leader;
  CvUnit* cached=negative?0:(erased?reinterpret_cast<CvUnit*>(1):&leader);
  follower.m_pCommanderCache=follower.m_pCommodoreCache=cached;
  const int before=epoch(kind),otherBefore=epoch(!kind);
  setRole(leader,kind,false);
  assert(Comp::live==0&&!leader.isCommander()&&!leader.isCommodore());
  assert(player.lists==1&&leader.tile.removes==(points>0?1:0));
  assert(epoch(!kind)==otherBefore);
  if(epoch(kind)==before) {
   puts(kind?"FAIL missing removal invalidation: exhausted commodore":
             "FAIL missing removal invalidation: exhausted commander");++failures;
  } else {
   if(erased)player.unit=0;
   CvUnit* result=kind?follower.getCommodore():follower.getCommander();
   assert(result==0&&follower.slow==1);
  }
  const int after=epoch(kind);
  setRole(leader,kind,false);assert(epoch(kind)==after&&player.lists==1);
  ++cases;
 }
 for(int kind=0;kind<2;++kind) {
  CvUnit leader;player=Player();leader.domain=kind?DOMAIN_SEA:DOMAIN_LAND;
  const int before=epoch(kind);setRole(leader,kind,true);
  assert(epoch(kind)>before&&leader.tile.adds==1&&leader.changes==1&&player.lists==1);
  const int created=epoch(kind);setRole(leader,kind,true);
  assert(epoch(kind)==created&&player.lists==1&&leader.changes==1);
  assert(leader.profileChanges==1&&leader.m_iMaxMoveCacheTurn==-1);
  setRole(leader,kind,false);assert(leader.tile.removes==1&&player.lists==2);
  assert(leader.profileChanges==2);
 }
 CvUnit sea;sea.domain=DOMAIN_SEA;const int before=s_iCommanderEpoch;
 sea.setCommander(true);assert(!sea.isCommander()&&s_iCommanderEpoch==before);
 assert(Comp::live==0);
 if(failures)return 1;
 assert(cases==16);
 puts("PASS 16 production removal scenarios: exhausted/ready commander and commodore, stale/null cached answers, deleted/live IDs, field counts, role lists, no-op/creation/domain guards and component lifetime");
}
'''
compile_and_run(fixture.replace('PRODUCTION', production),
                'command_cache_removal')
