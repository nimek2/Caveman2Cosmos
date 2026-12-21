
"""Exercise the production coast/water index and the turn-scoped frontier."""
from NativeRegression import ROOT,compile_and_run

source=(ROOT/'Sources/CvMap.cpp').read_text(encoding='latin1')
code=source[source.index('namespace\n{\n\tstruct MapExplorationFrontier'):source.index('CvMap::CvMap(')]
fixture=r'''
#include <cassert>
#include <cstdio>
#include <map>
#include <vector>
#define foreach_(item, list) for(size_t fixtureIndex=0;fixtureIndex<(list).size();++fixtureIndex) for(bool once=true;once;once=false) for(item=(list)[fixtureIndex];once;once=false)
typedef int TeamTypes;
struct CvPlot {
 bool water, revealed, frontier;
 std::vector<const CvPlot*> neighbors;
 bool isWater() const {return water;}
 bool isRevealed(int,bool) const {return revealed;}
 bool isAdjacentNonrevealed(int) const {return frontier;}
 const std::vector<const CvPlot*>& adjacent() const {return neighbors;}
};
struct CvMap {
 std::vector<CvPlot> tiles;
 int numPlots() const {return (int)tiles.size();}
 const CvPlot* plotByIndex(int i) const {return &tiles[i];}
 const std::vector<int>& AI_coastalLandPlots() const;
 const std::vector<int>& AI_waterPlots() const;
 const std::vector<int>& AI_explorationFrontier(TeamTypes) const;
 static void AI_invalidateCoastalPlots();
};
struct Globals {
 int turn;
 Globals& getGame(){return *this;}
 int getGameTurn() const {return turn;}
} GC;
PRODUCTION
int main(){
 CvMap map;
 map.tiles.resize(6);
 for(int i=0;i<6;++i){
  map.tiles[i].water=(i%2)==0;map.tiles[i].revealed=false;map.tiles[i].frontier=false;
  if(i>0)map.tiles[i].neighbors.push_back(&map.tiles[i-1]);
 }
 assert(map.AI_waterPlots().size()==3 && map.AI_waterPlots()[1]==2);
 assert(map.AI_coastalLandPlots().size()==3 && map.AI_coastalLandPlots()[1]==3);
 map.tiles[2].water=false;CvMap::AI_invalidateCoastalPlots();
 assert(map.AI_waterPlots().size()==2 && map.AI_waterPlots()[1]==4);
 assert(map.AI_coastalLandPlots().size()==2 && map.AI_coastalLandPlots()[1]==5);
 GC.turn=10;map.tiles[4].revealed=map.tiles[4].frontier=true;
 assert(map.AI_explorationFrontier(0).size()==1 && map.AI_explorationFrontier(0)[0]==4);
 map.tiles[3].revealed=map.tiles[3].frontier=true;
 assert(map.AI_explorationFrontier(0).size()==1);
 assert(map.AI_explorationFrontier(1).size()==2 && map.AI_explorationFrontier(1)[0]==3);
 ++GC.turn;
 assert(map.AI_explorationFrontier(0).size()==2 && map.AI_explorationFrontier(0)[0]==3);
 delete searchIndices;
 puts("PASS coast/water order and topology invalidation; frontier rebuilt on demand per team and turn");
}
'''
compile_and_run(fixture.replace('PRODUCTION',code),'map_search_indices')
