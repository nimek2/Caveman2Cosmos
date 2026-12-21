"""Real owned getter and ownership notification; worker traversal is separate."""
from PerformancePortTestSupport import ROOT, function, compile_and_run
player=(ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1')
player_h=(ROOT/'Sources/CvPlayer.h').read_text(encoding='latin1')
header=(ROOT/'Sources/AIPlotCandidateIndex.h').read_text()
plot=(ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1')
owner=function(plot,'void CvPlot::setOwner(')
assignment_start=owner.index('m_eOwner = eNewValue;')
assignment_end=owner.index('setWorkingCityOverride(NULL);',assignment_start)
assignment=owner[assignment_start:assignment_end]
map_source=(ROOT/'Sources/CvMap.cpp').read_text(encoding='latin1')
map_uninit=function(map_source,'void CvMap::uninit(')
map_guard=function(map_uninit,'if (CvPlayerAI::areStaticsInitialized())')
inlines='\n'.join(function(player_h,sig) for sig in (
    'const std::vector<int>* cachedOwnedPlotIndices(MapTypes map) const',
    'void invalidateOwnedPlotCandidates() const',
    'void invalidateOwnedPlotCandidates(MapTypes map) const',
    'void updateOwnedPlotCandidate(MapTypes map, int index, bool owned) const'))
fixture=r'''
namespace TradeNetworkViews { template<class Plot> void invalidatePlot(const Plot&) {} }
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
typedef int PlayerTypes;typedef int MapTypes;
const int NO_PLAYER=-1,MAX_PLAYERS=4;
int currentMap=0;long mapVisits=0;
#define CURRENT_MAP currentMap
struct CvPlot {int m_eOwner,x;int getOwner()const{return m_eOwner;}int getX()const{return x;}int getY()const{return 0;}void assign(PlayerTypes);};
struct Map {int id;std::vector<CvPlot> tiles;int getType()const{return id;}int numPlots()const{return tiles.size();}
 const CvPlot* plotByIndex(int i)const{++mapVisits;return &tiles[i];}int plotNum(int x,int y)const{assert(y==0);return x;}void invalidateForReset();};
struct Globals {Map maps[3];Map& getMap(){return maps[currentMap];}} GC;
'''+header+r'''
struct CvPlayer {int id;mutable AIPlotCandidateIndex m_ownedPlotCandidates;int getID()const{return id;}
 const std::vector<int>& getOwnedPlotIndices()const;
'''+inlines+r'''
};
CvPlayer players[MAX_PLAYERS];
#define GET_PLAYER(p) players[(p)]
struct CvPlayerAI {static bool areStaticsInitialized(){return true;}};
void Map::invalidateForReset(){
'''+map_guard+r'''
}
void CvPlot::assign(PlayerTypes eNewValue){if(m_eOwner==eNewValue)return;const PlayerTypes eOldOwner=m_eOwner;
'''+assignment+r'''
}
'''+function(player,'const std::vector<int>& CvPlayer::getOwnedPlotIndices(')+r'''
unsigned seed=778;int rnd(int n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
std::vector<int> expected(int player){std::vector<int> out;for(int i=0;i<GC.getMap().numPlots();++i)if(GC.getMap().tiles[i].m_eOwner==player)out.push_back(i);return out;}
void check(int player){bool warm=players[player].m_ownedPlotCandidates.ready(CURRENT_MAP);long before=mapVisits;
 assert(players[player].getOwnedPlotIndices()==expected(player));assert(mapVisits-before==(warm?0:GC.getMap().numPlots()));}
void warmAll(){for(int p=0;p<MAX_PLAYERS;++p)check(p);}
void batchAndResetChecks(){currentMap=0;
 GC.getMap().tiles[0].assign(0);GC.getMap().tiles[1].assign(1);GC.getMap().tiles[2].assign(NO_PLAYER);warmAll();
 const std::vector<int>* borrowed[MAX_PLAYERS];std::vector<int> snapshots[MAX_PLAYERS];
 for(int p=0;p<MAX_PLAYERS;++p){borrowed[p]=&players[p].getOwnedPlotIndices();snapshots[p]=*borrowed[p];}
 long visits=mapVisits;
 GC.getMap().tiles[0].assign(1);GC.getMap().tiles[0].assign(2);GC.getMap().tiles[0].assign(0);
 GC.getMap().tiles[1].assign(2);GC.getMap().tiles[1].assign(1);
 GC.getMap().tiles[2].assign(3);GC.getMap().tiles[2].assign(NO_PLAYER);
 for(int p=0;p<MAX_PLAYERS;++p)assert(*borrowed[p]==snapshots[p]);
 warmAll();assert(mapVisits==visits);for(int p=0;p<MAX_PLAYERS;++p)assert(*borrowed[p]==snapshots[p]);
 for(int round=0;round<130;++round)for(int offset=0;offset<64;++offset){CvPlot& tile=GC.getMap().tiles[(offset*17+round)%64];tile.assign(0);tile.assign(1);tile.assign((round+offset)%5-1);}
 for(int p=0;p<MAX_PLAYERS;++p)assert(*borrowed[p]==snapshots[p]);
 warmAll();assert(mapVisits==visits);
 for(int p=0;p<MAX_PLAYERS;++p)assert(*players[p].cachedOwnedPlotIndices(CURRENT_MAP)==expected(p));
 GC.getMap().tiles[0].assign(0);warmAll();
 const std::vector<int>& beforeReset=players[0].getOwnedPlotIndices();const std::vector<int> saved=beforeReset;
 GC.getMap().tiles[0].assign(1);GC.getMap().invalidateForReset();
 assert(beforeReset==saved);for(int p=0;p<MAX_PLAYERS;++p)assert(!players[p].m_ownedPlotCandidates.ready(CURRENT_MAP));
 for(int i=0;i<1000;++i)GC.getMap().tiles[i].m_eOwner=i%5-1;
 warmAll();visits=mapVisits;warmAll();assert(mapVisits==visits);
 currentMap=1;check(0);GC.maps[0].invalidateForReset();assert(players[0].m_ownedPlotCandidates.ready(1));
 currentMap=0;warmAll();GC.getMap().tiles[0].assign(3);
 for(int p=0;p<MAX_PLAYERS;++p)players[p].invalidateOwnedPlotCandidates();
 warmAll();visits=mapVisits;warmAll();assert(mapVisits==visits);
}
int main(){for(int p=0;p<MAX_PLAYERS;++p)players[p].id=p;
 for(int m=0;m<3;++m){GC.maps[m].id=m;GC.maps[m].tiles.resize(1000);for(int i=0;i<1000;++i){GC.maps[m].tiles[i].x=i;GC.maps[m].tiles[i].m_eOwner=rnd(5)-1;}}
 batchAndResetChecks();long queries=0;
 for(int t=0;t<12000;++t){currentMap=rnd(3);int tile=rnd(1000),newOwner=rnd(5)-1;
  GC.getMap().tiles[tile].assign(newOwner);
  CvPlayer& p=players[rnd(MAX_PLAYERS)];check(p.id);std::vector<int> oracle=expected(p.id);long visits=mapVisits;
  for(int repeat=0;repeat<8;++repeat){const std::vector<int>& actual=p.getOwnedPlotIndices();assert(actual==oracle);assert(mapVisits==visits);++queries;}
  std::vector<int> reverse(oracle.rbegin(),oracle.rend()),actual;
  const std::vector<int>& indices=p.getOwnedPlotIndices();for(size_t i=indices.size();i>0;--i)actual.push_back(indices[i-1]);assert(reverse==actual);
 }
 printf("PASS %ld warm actual owned-index queries: actual assignment notifications, deferred batches, cancellations, map switches, capture, neutral plots, reset and stable reverse route order; no warm map scan\n",queries);
 printf("MEMORY index header=%u B, entries=4 B per owned plot plus pending delta storage; no save fields\n",(unsigned)sizeof(AIPlotCandidateIndex));
}
'''
if __name__=='__main__':
    source=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
    scan=function(source,'bool CvUnitAI::AI_routeTerritory(')
    # Preserve the owned-index contract; WorkerRouteScanRegression covers ranking.
    assert 'getOwnedPlotIndices()' in scan and 'map.numPlots()' not in scan
    assert 'plotX->getOwner() != ePlayer' in scan
    assert owner.count('m_eOwner = eNewValue;')==1
    assert owner.count('updateOwnedPlotCandidate(')==assignment.count('updateOwnedPlotCandidate(')==2
    assert 'invalidateOwnedPlotCandidates(' not in owner
    assert 'updateOwnedPlotCandidate(' not in owner[assignment_end:]
    assert owner.index('GET_PLAYER(eNewValue).acquireCity(')<assignment_start
    assert '.invalidateOwnedPlotCandidates(getType());' in map_guard
    assert 'cachedOwnedPlotIndices' not in map_guard and 'CURRENT_MAP' not in map_guard
    assert map_uninit.index(map_guard)<map_uninit.index('SAFE_DELETE_ARRAY(m_pMapPlots)')
    for sig in ('void CvPlayer::uninit(', 'void CvPlayer::read(', 'void CvPlayer::recalculateModifiers('):
        assert 'invalidateOwnedPlotCandidates();' in function(player,sig)
    assert 'uninit();' in function(player,'void CvPlayer::reset(')
    assert 'uninit();' in function(map_source,'void CvMap::reset(')
    compile_and_run(fixture,'ai_owned_plots')
