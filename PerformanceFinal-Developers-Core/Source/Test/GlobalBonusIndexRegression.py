"""Global resource rows and actual owned-bonus tally vs the former full scan."""
from NativeRegression import ROOT, function, compile_and_run
import subprocess

map_source=(ROOT/'Sources/CvMap.cpp').read_text('latin1')
player_source=(ROOT/'Sources/CvPlayer.cpp').read_text('latin1')
plot_source=(ROOT/'Sources/CvPlot.cpp').read_text('latin1')
old=subprocess.check_output(['git','show','cea303992:Sources/CvPlayer.cpp'],cwd=ROOT).decode('latin1')
assert 'updateBonusPlot(*this, eOldBonus);' in function(plot_source,'void CvPlot::setBonusType(')
assert 'plot.getBonusType());' in function(map_source,'void CvMap::rebuildOwnedResourcePlotCache(')
source=r'''
#include <vector>
#include <map>
#include <cassert>
#include <cstdio>
#include <algorithm>
typedef int BonusTypes;typedef int TeamTypes;typedef int TechTypes;
enum{NO_PLAYER=-1,NO_BONUS=-1,NO_TEAM=-1,NO_TECH=-1,MAX_PLAYERS=4,MAX_TEAMS=4,COMMERCE_CULTURE=0};
#define PROFILE(x)
#define TERRITORY_SCOPE(a,b,c)
#define TERRITORY_VISIT(a,b)
#define TERRITORY_BODY(a)
#define FErrorMsg(x) assert(false)
#define foreach_(decl,seq) for(decl:seq)
#include "OwnedResourcePlotCache.h"
struct Bonus{int reveal;int getTechReveal()const{return reveal;}};
struct Team{bool tech[5],force[12];bool isHasTech(int t)const{return t==NO_TECH||tech[t];}bool isForceRevealedBonus(int b)const{return force[b];}}teams[4];
#define GET_TEAM(x) teams[x]
struct CvPlot{int id,m_eBonusType,owner;bool radius,seen[4];
 int getX()const{return id;}int getY()const{return 0;}int getOwner()const{return owner;}
 bool isCityRadius()const{return radius;}bool isRevealed(int t,bool)const{return seen[t];}
 int getBonusType(int team=NO_TEAM)const;};
struct CvCity{int owner,culture;std::vector<const CvPlot*>tiles;
 int getCommerceRate(int)const{return culture;}
 int AI_countNumBonuses(int bonus,bool ours,bool neutral,int)const{
  int n=0;for(const CvPlot*p:tiles)if(p->getBonusType(owner)==bonus&&((ours&&p->owner==owner)||(neutral&&p->owner==NO_PLAYER)))++n;return n;}};
struct CvMap{OwnedResourcePlotCache cache;std::vector<CvPlot>tiles;mutable long reads;int builds;
 CvMap():reads(0),builds(0){}int numPlots()const{return(int)tiles.size();}
 CvPlot*plotByIndex(int n)const{++reads;return const_cast<CvPlot*>(&tiles[n]);}
 int plotNum(int x,int)const{return x;}
 void rebuildOwnedResourcePlotCache(){++builds;cache.begin(0,4);for(const CvPlot&p:tiles)cache.append(p.id,p.owner,NO_BONUS,NO_BONUS,p.m_eBonusType);cache.complete();}
 const std::vector<int>&getBonusPlotIndices(int,int=NO_TEAM)const;void updateBonusPlot(const CvPlot&,int);
};
struct Game{int turn;int getGameTurn()const{return turn;}};
struct Globals{Game game;CvMap map;Bonus bonus[12];int getNumBonusInfos()const{return 12;}
 Game&getGame(){return game;}CvMap&getMap(){return map;}const Bonus&getBonusInfo(int b)const{return bonus[b];}}GC;
struct State{int owner,advanced,era;mutable int*m_cachedBonusCount;mutable int m_cachedBonusCountGameTurn;std::vector<const CvCity*>cityList;
 State():owner(0),advanced(-1),era(0),m_cachedBonusCount(0),m_cachedBonusCountGameTurn(-1){}~State(){delete[]m_cachedBonusCount;}
 int getID()const{return owner;}int getTeam()const{return owner;}int getAdvancedStartPoints()const{return advanced;}int getCurrentEra()const{return era;}
 const std::vector<const CvCity*>&cities()const{return cityList;}};
struct Before:State{int countOwnedBonuses(int)const;};struct After:State{int countOwnedBonuses(int)const;};
'''
source+=function(plot_source,'BonusTypes CvPlot::getBonusType(')+'\n'
source+=function(map_source,'const std::vector<int>& CvMap::getBonusPlotIndices(').replace('m_ownedResourcePlots','cache')+'\n'
source+=function(map_source,'void CvMap::updateBonusPlot(').replace('m_ownedResourcePlots','cache')+'\n'
source+=function(old,'int CvPlayer::countOwnedBonuses(').replace('CvPlayer::','Before::')+'\n'
source+=function(player_source,'int CvPlayer::countOwnedBonuses(').replace('CvPlayer::','After::')+'\n'
source+=r'''
unsigned seed=123;int rnd(int n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
int main(){Before before[4];After after[4];CvCity cities[4];GC.map.tiles.resize(143);
 for(int b=0;b<12;++b)GC.bonus[b].reveal=b%6-1;
 for(int i=0;i<143;++i){CvPlot&p=GC.map.tiles[i];p.id=i;p.owner=rnd(5)-1;p.radius=rnd(2);p.m_eBonusType=rnd(13)-1;for(bool&s:p.seen)s=rnd(2);}
 GC.map.rebuildOwnedResourcePlotCache();long checks=0;
 for(int event=0;event<5000;++event){
  CvPlot&p=GC.map.tiles[rnd(143)];int previous=p.m_eBonusType;p.m_eBonusType=rnd(13)-1;
  GC.map.updateBonusPlot(p,previous);p.owner=rnd(5)-1;p.radius=rnd(2);for(bool&s:p.seen)s=rnd(2);
  for(int t=0;t<4;++t){for(bool&v:teams[t].tech)v=rnd(2);for(bool&v:teams[t].force)v=rnd(7)==0;}
  // Global rows are exact and ascending; technology and forced revelation
  // change only the filtered view, without rebuilding or copying those rows.
  for(int b=0;b<12;++b){std::vector<int>expected;for(const CvPlot&x:GC.map.tiles)if(x.m_eBonusType==b)expected.push_back(x.id);
   assert(GC.map.getBonusPlotIndices(b)==expected);
   for(int t=0;t<4;++t){const bool visible=teams[t].isHasTech(GC.bonus[b].reveal)||teams[t].force[b];
    assert(GC.map.getBonusPlotIndices(b,t)==(visible?expected:std::vector<int>()));++checks;}
  }
  GC.game.turn=event;
  for(int t=0;t<4;++t){cities[t].owner=t;cities[t].culture=rnd(2);cities[t].tiles.clear();
   for(int i=0;i<25;++i)cities[t].tiles.push_back(&GC.map.tiles[rnd(143)]);
   before[t].owner=after[t].owner=t;before[t].advanced=after[t].advanced=rnd(2)?-1:100;before[t].era=after[t].era=rnd(5);
   before[t].cityList.assign(1,&cities[t]);after[t].cityList=before[t].cityList;
   for(int b=0;b<12;++b){assert(before[t].countOwnedBonuses(b)==after[t].countOwnedBonuses(b));++checks;}
  }
  assert(GC.map.builds==1);
 }
 // Unknown rows are rejected before cold initialization, with no plot reads.
 GC.map.cache.clear();for(int t=0;t<4;++t){for(bool&v:teams[t].tech)v=false;for(bool&v:teams[t].force)v=false;}
 long reads=GC.map.reads;assert(GC.map.getBonusPlotIndices(1,0).empty());assert(GC.map.reads==reads&&GC.map.builds==1);
 teams[0].force[1]=true;GC.map.getBonusPlotIndices(1,0);assert(GC.map.builds==2);
 printf("PASS global resources: %ld native filtered-row/tally comparisons after 5000 discovery/depletion/replacement, ownership and visibility events; one initialization, live technology/force reveal, unchanged advanced-start and city counts\n",checks);
}
'''
if __name__=='__main__':compile_and_run(source,'global_bonus_index')
