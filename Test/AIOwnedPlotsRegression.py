"""Real candidate getter, map/owner changes and preserved reverse route order."""
import subprocess
from PerformancePortTestSupport import ROOT, function, compile_and_run
player=(ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1')
header=(ROOT/'Sources/AIPlotCandidateIndex.h').read_text()
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
int currentMap=0;long mapVisits=0;
#define CURRENT_MAP currentMap
struct Plot {int owner;int getOwner()const{return owner;}};
struct Map {std::vector<Plot> tiles;int numPlots()const{return tiles.size();}const Plot* plotByIndex(int i)const{++mapVisits;return &tiles[i];}};
struct Globals {Map maps[3];Map& getMap(){return maps[currentMap];}} GC;
'''+header+r'''
struct CvPlayer {int id;mutable AIPlotCandidateIndex m_ownedPlotCandidates;int getID()const{return id;}
 const std::vector<int>& getOwnedPlotIndices()const;
 void invalidateOwnedPlotCandidates()const{m_ownedPlotCandidates.invalidate();}
};
'''+function(player,'const std::vector<int>& CvPlayer::getOwnedPlotIndices(')+r'''
unsigned seed=778;int rnd(int n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
int main(){CvPlayer players[4];for(int p=0;p<4;++p)players[p].id=p;
 for(int m=0;m<3;++m){GC.maps[m].tiles.resize(1000);for(int i=0;i<1000;++i)GC.maps[m].tiles[i].owner=rnd(5)-1;}
 long queries=0;
 for(int t=0;t<12000;++t){currentMap=rnd(3);int tile=rnd(1000);int old=GC.getMap().tiles[tile].owner,newOwner=rnd(5)-1;
  GC.getMap().tiles[tile].owner=newOwner;
  if(old>=0)players[old].invalidateOwnedPlotCandidates();if(newOwner>=0)players[newOwner].invalidateOwnedPlotCandidates();
  CvPlayer& p=players[rnd(4)];std::vector<int> expected;
  for(int i=0;i<1000;++i)if(GC.getMap().tiles[i].owner==p.id)expected.push_back(i);
  assert(p.getOwnedPlotIndices()==expected);long visits=mapVisits;
  for(int repeat=0;repeat<8;++repeat){const std::vector<int>& actual=p.getOwnedPlotIndices();assert(actual==expected);assert(mapVisits==visits);++queries;}
  std::vector<int> reverse(expected.rbegin(),expected.rend()), actual;
  const std::vector<int>& indices=p.getOwnedPlotIndices();for(size_t i=indices.size();i>0;--i)actual.push_back(indices[i-1]);assert(reverse==actual);
 }
 printf("PASS %ld warm actual owned-index queries: map switches, capture, neutral plots, stable reverse route order; no repeated map scan\n",queries);
 printf("MEMORY index header=%u B, entries=4 B per owned plot; no save fields\n",(unsigned)sizeof(AIPlotCandidateIndex));
}
'''
if __name__=='__main__':
    source=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
    old=subprocess.check_output(['git','show','5898416c2:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
    newloop='''	const std::vector<int>& ownedPlots = GET_PLAYER(ePlayer).getOwnedPlotIndices();
	for (size_t owned = ownedPlots.size(); owned > 0; --owned)
	{
		const int iI = ownedPlots[owned - 1];'''
    oldloop='''	for (int iI = map.numPlots() - 1; iI > -1; iI--)
	{'''
    assert function(source,'bool CvUnitAI::AI_routeTerritory(').replace(newloop,oldloop)==function(old,'bool CvUnitAI::AI_routeTerritory(')
    plot=(ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1')
    owner=function(plot,'void CvPlot::setOwner(')
    assert 'GET_PLAYER(eOldOwner).invalidateOwnedPlotCandidates();' in owner and 'GET_PLAYER(eNewValue).invalidateOwnedPlotCandidates();' in owner
    for sig in ('void CvPlayer::uninit(', 'void CvPlayer::read(', 'void CvPlayer::recalculateModifiers('):
        assert 'invalidateOwnedPlotCandidates();' in function(player,sig)
    compile_and_run(fixture,'ai_owned_plots')
