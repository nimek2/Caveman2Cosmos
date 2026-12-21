"""Compare actual shared-cache methods against the former full-map scan.

Runs offline with the game's VC 7.1 compiler. Optional verification builds use
C2C_VERIFY_RESOURCE_CACHE to compare the cache at every guard-table read.
"""
from pathlib import Path
import argparse
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def function(text, signature):
    start = text.index(signature)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def fixture(source):
    def read(name):
        return (source / name).read_text(encoding='utf-8')
    map_source = read('CvMap.cpp')
    player_source = read('CvPlayer.cpp')
    plot_source = read('CvPlot.cpp')
    team_source = read('CvTeam.cpp')
    game_source = read('CvGame.cpp')
    worker = function(read('CvWorkerService.cpp'), 'bool CvWorkerService::ImproveBonus(')
    preflight_start = worker.index('\tconst int searchRange =')
    preflight_end = worker.index('\n\tfor (CvReachablePlotSet::const_iterator', preflight_start)
    preflight = worker[preflight_start:preflight_end]
    preflight = preflight[:preflight.index('\n\tCvReachablePlotSet plotSet(')]
    assert worker.index('CvReachablePlotSet plotSet(') < worker.index('if (!hasCandidate) return false;')
    preflight += '\n\tif (!hasCandidate) return false;\n'
    previous_worker = subprocess.check_output(['git', '-C', str(source.parent), 'show',
        'e98f8d094:Sources/CvWorkerService.cpp']).decode('utf-8').replace('\r\n', '\n')
    previous_worker = function(previous_worker, 'bool CvWorkerService::ImproveBonus(')
    original_flood = '\tCvReachablePlotSet plotSet(unit->getGroup(), iBasePathFlags, unit->AI_searchRange(allowedMovementTurns), true, maxDistanceFromBorder);\n'
    assert worker[:preflight_start] + original_flood + worker[preflight_end:] == previous_worker

    turn = function(player_source, 'void CvPlayer::doTurnUnits()')
    assert 'm_guardableResourcePlots' not in turn and 'numPlots()' not in turn
    assert 'rebuildOwnedResourcePlotCache' not in turn
    for signature, assignment, hook in (
        ('void CvPlot::setOwner(', 'm_eOwner = eNewValue;', 'updateOwnedResourcePlot(*this, eOldOwner)'),
        ('void CvPlot::setBonusType(', 'm_eBonusType = eNewValue;', 'updateGuardableResourcePlot(*this)'),
        ('void CvPlot::setImprovementType(', 'm_eImprovementType = eNewImprovement;', 'updateGuardableResourcePlot(*this)'),
    ):
        body = function(plot_source, signature)
        assert body.index(assignment) < body.index(hook)
        if 'setOwner(' in signature:
            assert body.index(hook) < body.index('setWorkingCityOverride(NULL)')
        else:
            assert body.index(hook) < body.index('updatePlotGroupBonus(true)')
    team_change = function(player_source, 'void CvPlayer::setTeam(')
    assert team_change.index('setTeam(getID(), eTeam)') < team_change.index('refreshGuardableResourcePlots()')
    assert team_change.index('refreshGuardableResourcePlots()') < team_change.index('changeTeam(')
    init = function(game_source, 'void CvGame::onFinalInitialized(')
    assert init.index('m_bFinalInitialized = true') < init.index('rebuildOwnedResourcePlotCache()') < init.index('doPreTurn0()')
    uninit = function(map_source, 'void CvMap::uninit()')
    assert uninit.index('m_ownedResourcePlots.clear()') < uninit.index('SAFE_DELETE_ARRAY(m_pMapPlots)')
    recalc = function(game_source, 'void CvGame::recalculateModifiers()')
    assert recalc.index('GC.updateReplacements()') < recalc.index('refreshGuardableResourcePlots()')
    assert 'm_ownedResourcePlots' not in function(map_source, 'void CvMap::write(')

    old = subprocess.check_output(['git', '-C', str(source.parent), 'show',
        '30d4c870e927c6f29e16a2775dfccee816e0cbd5:Sources/CvPlayer.cpp']).decode('utf-8').replace('\r\n', '\n')
    old_turn = function(old, 'void CvPlayer::doTurnUnits()')
    old_scan = old_turn[old_turn.index('\tm_guardableResourcePlots.clear();'):old_turn.index('\talgo::for_each(groups()')]
    tech = function(team_source, 'void CvTeam::setHasTech(')
    start = tech.index('\tm_pabHasTech[eTech] = bNewValue;')
    end = tech.index('\n\t{\n\t\tTERRITORY_SCOPE(territoryProfile, TechAfter', start)
    actual_tech_event = tech[start:end]

    stubs = r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <map>
#include <algorithm>
typedef int BonusTypes;
typedef int ImprovementTypes;
typedef int TechTypes;
typedef int PlayerTypes;
typedef int TeamTypes;
typedef int MapTypes;
enum {NO_PLAYER=-1, NO_BONUS=-1, NO_IMPROVEMENT=-1, NO_TECH=-1, NO_TEAM=-1,
      MAX_PLAYERS=8, MAX_TEAMS=5, NUM_MAPS=3, BONUSES=12, TECHS=7};
#define PROFILE_FUNC() ((void)0)
#define FAssertMsg(a,b) assert(a)
#define FErrorMsg(a) assert(false)
#define OutputDebugString(a) ((void)0)
#define FASSERT_BOUNDS(a,b,c) assert((c)>=(a)&&(c)<(b))
#define C2C_VERIFY_RESOURCE_CACHE
#include "OwnedResourcePlotCache.h"
namespace TradeDecisionCache {void technologyChanged(int){}}
namespace TradeNetworkViews {void invalidateBonusAccess(int){}}
struct CvBonusInfo {
 int obsolete;
 int getTechObsolete() const {return obsolete;}
};
struct CvImprovementInfo {
 unsigned trades;
 bool isImprovementBonusTrade(int bonus)const{return (trades&(1U<<bonus))!=0;}
};
struct CvPlot {
 int owner,m_eBonusType,improvement,index;
 int getOwner()const{return owner;}
 int getTeam()const;
 bool isWater()const{return false;}
 int getBonusType()const{return m_eBonusType;}
 int getImprovementType()const{return improvement;}
 int getX()const{return index%40;}
 int getY()const{return index/40;}
 const CvPlot* getWorkingCity()const{return index%7==0?this:NULL;}
 BonusTypes getNonObsoleteBonusType(TeamTypes)const;
};
struct CvMap {
 OwnedResourcePlotCache m_ownedResourcePlots;
 std::vector<CvPlot> plots;
 int type;
 mutable long reads;
 CvMap():type(0),reads(0){}
 int getType()const{return type;}
 int numPlots()const{return (int)plots.size();}
 CvPlot* plotByIndex(int index)const {++reads;return const_cast<CvPlot*>(&plots[index]);}
 int plotNum(int x,int y)const{return y*40+x;}
 void rebuildOwnedResourcePlotCache();
 const std::vector<int>& getOwnedPlotIndices(PlayerTypes)const;
 const std::vector<int>* cachedOwnedPlotIndices(PlayerTypes)const;
 const std::map<int,BonusTypes>& getGuardableResourcePlots(PlayerTypes)const;
 const std::map<int,BonusTypes>& getUnimprovedBonusPlots(PlayerTypes)const;
 void invalidatePlayerBorders(const CvPlot&,PlayerTypes){}
 void invalidateAdjacentLandPlots(TeamTypes){}
 void updateOwnedResourcePlot(const CvPlot&,PlayerTypes);
 void updateGuardableResourcePlot(const CvPlot&);
 void refreshGuardableResourcePlots(PlayerTypes,TechTypes=NO_TECH);
 void refreshGuardableResourcePlots();
 bool verifyOwnedResourcePlotCache(PlayerTypes)const;
};
struct CvPlayer {
 int id,team;
 std::map<int,BonusTypes> m_guardableResourcePlots;
 int getID()const{return id;}
 int getTeam()const{return team;}
 const std::vector<int>& getOwnedPlotIndices()const;
 const std::vector<int>* cachedOwnedPlotIndices(MapTypes)const;
 const std::map<int,BonusTypes>& getGuardableResourcePlots()const;
 void refreshGuardableResourcePlots(TechTypes=NO_TECH);
 void oldScan();
};
struct CvTeam {
 int id;
 bool m_pabHasTech[TECHS];
 int getID()const{return id;}
 bool isBonusObsolete(BonusTypes)const;
 void actualTechEvent(TechTypes eTech,bool bNewValue);
};
struct Game {bool initialized;bool isFinalInitialized()const{return initialized;}};
struct Globals {
 Game game;
 Game& getGame(){return game;}
 CvMap maps[NUM_MAPS];
 CvPlayer players[MAX_PLAYERS];
 CvTeam teams[MAX_TEAMS];
 CvBonusInfo bonuses[BONUSES];
 CvImprovementInfo improvements[5];
 int current;
 CvMap& getMap(){return maps[current];}
 CvMap& getMapByIndex(int i){return maps[i];}
 const CvImprovementInfo& getImprovementInfo(int i)const{return improvements[i];}
 const CvBonusInfo& getBonusInfo(int i)const{return bonuses[i];}
 int getNumBonusInfos()const{return BONUSES;}
} GC;
#define GET_PLAYER(x) GC.players[x]
#define GET_TEAM(x) GC.teams[x]
int CvPlot::getTeam()const{return owner==NO_PLAYER?-1:GET_PLAYER(owner).getTeam();}
void forgetAdjacencyMap(const CvMap*){}
void forgetPlayerBorderMap(const CvMap*){}
bool CvTeam::isBonusObsolete(BonusTypes bonus)const {
 int tech=GC.getBonusInfo(bonus).getTechObsolete();
 return tech!=NO_TECH && m_pabHasTech[tech];
}
'''
    methods = function(plot_source, 'BonusTypes CvPlot::getNonObsoleteBonusType(')
    methods += '\n' + function(map_source, 'BonusTypes guardableResourceBonus(')
    for signature in (
        'void CvMap::rebuildOwnedResourcePlotCache()',
        'const std::vector<int>& CvMap::getOwnedPlotIndices(',
        'const std::vector<int>* CvMap::cachedOwnedPlotIndices(',
        'const std::map<int, BonusTypes>& CvMap::getGuardableResourcePlots(',
        'const std::map<int, BonusTypes>& CvMap::getUnimprovedBonusPlots(',
        'void CvMap::updateOwnedResourcePlot(',
        'void CvMap::updateGuardableResourcePlot(',
        'void CvMap::refreshGuardableResourcePlots(PlayerTypes',
        'void CvMap::refreshGuardableResourcePlots()',
        'bool CvMap::verifyOwnedResourcePlotCache(',
    ):
        methods += '\n' + function(map_source, signature)
    for signature in (
        'const std::vector<int>& CvPlayer::getOwnedPlotIndices()',
        'const std::vector<int>* CvPlayer::cachedOwnedPlotIndices(',
        'const std::map<int, BonusTypes>& CvPlayer::getGuardableResourcePlots()',
        'void CvPlayer::refreshGuardableResourcePlots(',
    ):
        methods += '\n' + function(player_source, signature)
    methods += '\nvoid CvPlayer::oldScan(){\n' + old_scan + '\n}\n'
    methods += '\nvoid CvTeam::actualTechEvent(TechTypes eTech,bool bNewValue){\n' + actual_tech_event + '\n}\n'
    methods += r'''
struct CvUnitAI {
 int owner,x,y;
 int getX()const{return x;}int getY()const{return y;}
 int getTeam()const{return GET_PLAYER(owner).getTeam();}
 int AI_searchRange(int turns)const{return turns;}
};
int stepDistance(int x,int y,int tx,int ty){return std::max(abs(tx-x),abs(ty-y));}
bool actualWorkerPreflight(CvUnitAI* unit,int allowedMovementTurns){
 const int unitOwner=unit->owner;
''' + preflight + '\nreturn true;\n}\n'
    tests = r'''
static unsigned seed=173;
static int randomInt(int count){seed=1664525U*seed+1013904223U;return (seed>>8)%count;}
static long comparisons=0;
static void check(){
 for(int m=0;m<NUM_MAPS;++m){
  GC.current=m;
  for(int p=NO_PLAYER;p<MAX_PLAYERS;++p){
   std::map<int,BonusTypes> expected;
   for(int i=0;i<GC.maps[m].numPlots();++i){
    const CvPlot& plot=GC.maps[m].plots[i];
    if(plot.owner==p && plot.improvement==NO_IMPROVEMENT && plot.m_eBonusType!=NO_BONUS)
     expected[i]=plot.m_eBonusType;
   }
   assert(GC.maps[m].getUnimprovedBonusPlots(p)==expected);
  }
  for(int p=0;p<MAX_PLAYERS;++p){
   CvPlayer& player=GET_PLAYER(p);player.oldScan();
   assert(player.getGuardableResourcePlots()==player.m_guardableResourcePlots);
   assert(GC.maps[m].verifyOwnedResourcePlotCache(p));
   for(int q=0;q<3;++q){
    CvUnitAI worker={p,randomInt(40),randomInt(40)};const int range=randomInt(12);
    bool expected=false;
    for(int i=0;i<GC.maps[m].numPlots();++i){const CvPlot& tile=GC.maps[m].plots[i];
     if((tile.owner==p || tile.owner==NO_PLAYER) && tile.improvement==NO_IMPROVEMENT
      && tile.getWorkingCity()==NULL && tile.getNonObsoleteBonusType(worker.getTeam())!=NO_BONUS
      && stepDistance(worker.x,worker.y,tile.getX(),tile.getY())<=range){expected=true;break;}
    }
    assert(actualWorkerPreflight(&worker,range)==expected);
   }
   ++comparisons;
  }
 }
}
static void populate(CvMap& map,int count){
 map.plots.resize(count);
 for(int i=0;i<count;++i){CvPlot& plot=map.plots[i];
  plot.index=i;plot.owner=randomInt(MAX_PLAYERS+1)-1;
  plot.m_eBonusType=randomInt(BONUSES+1)-1;plot.improvement=randomInt(6)-1;
 }
}
static void ownerEvent(CvMap& map,CvPlot& plot,int owner){
 int old=plot.owner;plot.owner=owner;map.updateOwnedResourcePlot(plot,old);
}
static long allReads(){long total=0;for(int m=0;m<NUM_MAPS;++m)total+=GC.maps[m].reads;return total;}
int main(){
 for(int p=0;p<MAX_PLAYERS;++p){GC.players[p].id=p;GC.players[p].team=p%MAX_TEAMS;}
 for(int t=0;t<MAX_TEAMS;++t){GC.teams[t].id=t;for(int k=0;k<TECHS;++k)GC.teams[t].m_pabHasTech[k]=false;}
 for(int b=0;b<BONUSES;++b)GC.bonuses[b].obsolete=b%TECHS;
 for(int i=0;i<5;++i)GC.improvements[i].trades=(0x555U<<i)&0xfffU;
 GC.improvements[0].trades=0xfffU;
 // A pre-final ownership query must not inspect partially loaded team state.
 GC.game.initialized=false;
 GC.maps[0].type=0;populate(GC.maps[0],100);
 GC.maps[0].getOwnedPlotIndices(0);
 for(int p=0;p<MAX_PLAYERS;++p)assert(GC.maps[0].getGuardableResourcePlots(p).empty());
 GC.game.initialized=true;
 for(int m=0;m<NUM_MAPS;++m){GC.maps[m].m_ownedResourcePlots.clear();GC.maps[m].reads=0;}
 // Startup/load: notifications on a cold cache do no work; one scan fills all owners.
 for(int m=0;m<NUM_MAPS;++m){CvMap& map=GC.maps[m];map.type=m;populate(map,1200+m*37);
  map.updateGuardableResourcePlot(map.plots[0]);assert(map.reads==0);
  assert(map.cachedOwnedPlotIndices(0)==NULL);map.rebuildOwnedResourcePlotCache();
  assert(map.reads==map.numPlots());
 }
 check();
 // Warm owned-list reads and switching maps never rebuild or visit plot objects.
 long before=allReads();
 for(int n=0;n<12000;++n){GC.current=n%NUM_MAPS;
  const CvPlayer& player=GET_PLAYER(n%MAX_PLAYERS);
  assert(player.cachedOwnedPlotIndices(GC.current)!=NULL);player.getOwnedPlotIndices();
 }
 assert(allReads()==before);
 // Cold recovery is shared too: subsequent players require no extra scan.
 CvMap& first=GC.maps[0];first.m_ownedResourcePlots.clear();before=first.reads;GC.current=0;
 for(int p=0;p<MAX_PLAYERS;++p)GET_PLAYER(p).getOwnedPlotIndices();
 assert(first.reads-before==first.numPlots());check();
 // Explicit additions/removals/transfers, unrevealed resources, and tech rollback.
 CvPlot& target=first.plots[0];ownerEvent(first,target,0);
 target.m_eBonusType=0;target.improvement=0;first.updateGuardableResourcePlot(target);
 assert(first.getGuardableResourcePlots(0).find(0)!=first.getGuardableResourcePlots(0).end());
 GC.teams[0].actualTechEvent(0,true);assert(first.getGuardableResourcePlots(0).count(0)==0);
 GC.teams[0].actualTechEvent(0,false);assert(first.getGuardableResourcePlots(0).count(0)==1);
 target.m_eBonusType=NO_BONUS;first.updateGuardableResourcePlot(target);check();
 target.m_eBonusType=0;first.updateGuardableResourcePlot(target);check();
 target.improvement=NO_IMPROVEMENT;first.updateGuardableResourcePlot(target);check();
 target.improvement=0;first.updateGuardableResourcePlot(target);check();
 ownerEvent(first,target,1);check();ownerEvent(first,target,NO_PLAYER);check();
 ownerEvent(first,target,0);check();
 // Technology with no obsolete resources causes no plot access.
 for(int b=0;b<BONUSES;++b)if(GC.bonuses[b].obsolete==TECHS-1)GC.bonuses[b].obsolete=NO_TECH;
 for(int m=0;m<NUM_MAPS;++m)GC.maps[m].refreshGuardableResourcePlots();
 before=allReads();GC.teams[0].actualTechEvent(TECHS-1,true);assert(allReads()==before);check();
 // Random mutations compare the full original scanner after every event.
 for(int event=0;event<1800;++event){
  int m=randomInt(NUM_MAPS);CvMap& map=GC.maps[m];CvPlot& plot=map.plots[randomInt(map.numPlots())];
  switch(event%7){
   case 0:ownerEvent(map,plot,randomInt(MAX_PLAYERS+1)-1);break;
   case 1:plot.m_eBonusType=randomInt(BONUSES+1)-1;map.updateGuardableResourcePlot(plot);break;
   case 2:plot.improvement=randomInt(6)-1;map.updateGuardableResourcePlot(plot);break;
   case 3:{int t=randomInt(MAX_TEAMS),k=randomInt(TECHS);GC.teams[t].actualTechEvent(k,!GC.teams[t].m_pabHasTech[k]);break;}
   case 4:{int p=randomInt(MAX_PLAYERS);GET_PLAYER(p).team=randomInt(MAX_TEAMS);GET_PLAYER(p).refreshGuardableResourcePlots();break;}
   case 5:ownerEvent(map,plot,plot.owner);map.updateGuardableResourcePlot(plot);break;
   case 6:GC.current=m;GET_PLAYER(randomInt(MAX_PLAYERS)).getOwnedPlotIndices();break;
  }
  check();
 }
 // Recalc updates only owned plots, including candidates previously excluded.
 for(int i=0;i<5;++i)GC.improvements[i].trades^=0xfffU;
 long ownedCount=0;for(int m=0;m<NUM_MAPS;++m)for(int p=0;p<MAX_PLAYERS;++p)ownedCount+=(long)GC.maps[m].getOwnedPlotIndices(p).size();
 before=allReads();for(int m=0;m<NUM_MAPS;++m)GC.maps[m].refreshGuardableResourcePlots();
 assert(allReads()-before==ownedCount);check();
 // The diagnostic reports missed changes and never repairs them.
 target.owner=0;target.m_eBonusType=0;target.improvement=NO_IMPROVEMENT;
 first.rebuildOwnedResourcePlotCache();target.improvement=0;GC.improvements[0].trades=0xfffU;
 GC.teams[GET_PLAYER(0).team].m_pabHasTech[0]=false;
 assert(!first.verifyOwnedResourcePlotCache(0));assert(!first.verifyOwnedResourcePlotCache(0));
 for(int m=0;m<NUM_MAPS;++m)GC.maps[m].refreshGuardableResourcePlots();check();
 // Raw save-load/regeneration assignments discard the old map cache first.
 for(int cycle=0;cycle<4;++cycle){
  for(int m=0;m<NUM_MAPS;++m){CvMap& map=GC.maps[m];map.m_ownedResourcePlots.clear();populate(map,900+cycle*51+m*13);
   before=map.reads;map.rebuildOwnedResourcePlotCache();assert(map.reads-before==map.numPlots());}
  check();
 }
 printf("PASS %ld player/map comparisons against the original scan, 1800 events, 3 maps\n",comparisons);
 printf("PASS shared initialization, warm reads without scans, ownership, depletion/restoration, improvements, tech rollback, team changes, recalc and raw reload\n");
}
'''
    return stubs + '\n' + methods + '\n' + tests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, default=ROOT / 'Sources')
    parser.add_argument('--output-directory', type=Path, default=ROOT / 'Build/NativeAIRegression/GuardableResourceCache')
    parser.add_argument('--dependency-root', type=Path)
    args = parser.parse_args()
    source = args.source_root.resolve()
    if args.dependency_root:
        deps = args.dependency_root
    else:
        common = Path(subprocess.check_output(['git', '-C', str(source.parent), 'rev-parse', '--git-common-dir'], text=True).strip())
        if not common.is_absolute():
            common = source.parent / common
        deps = common.resolve().parent / 'Build/deps'
    out = args.output_directory.resolve()
    out.mkdir(parents=True, exist_ok=True)
    path = out / 'guardable_resource_cache.cpp'
    path.write_text(fixture(source), encoding='ascii')
    sdk = deps / 'Microsoft Visual C++ Toolkit 2003'
    env = dict(os.environ)
    env['PATH'] = str(sdk / 'bin') + os.pathsep + env['PATH']
    subprocess.run([str(sdk / 'bin/cl.exe'), '/nologo', '/O2', '/MD', '/EHsc', '/Zc:forScope',
        '/I'+str(sdk / 'include'), '/I'+str(source), '/Feguardable_resource_cache.exe', path.name,
        '/link', '/LIBPATH:'+str(sdk / 'lib')], cwd=out, env=env, check=True)
    subprocess.run([str(out / 'guardable_resource_cache.exe')], cwd=out, env=env, check=True)


if __name__ == '__main__':
    main()
