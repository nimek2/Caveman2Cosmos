#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstddef>
#include <algorithm>
#include <map>
#include <vector>
#include "ExplorationFrontierCache.h"
typedef int TeamTypes;
typedef int MapTypes;
typedef unsigned __int64 uint64_t;
enum {MAX_TEAMS=51,NUM_DIRECTION_TYPES=8,NUM_MAPS=4};
#define PROFILE_FUNC() ((void)0)
#define FASSERT_BOUNDS(a,b,c) assert((c)>=(a)&&(c)<(b))
#define FErrorMsg(a) assert(false)
#undef OutputDebugString
#define OutputDebugString(a) ((void)0)
#ifdef FRONTIER_BENCHMARK
#define COUNT_READ(field) ((void)0)
#else
#define COUNT_READ(field) (++field)
#endif
struct CvMap;
#pragma pack(push,4)
struct CvPlot {
 char beforeXY[152];short m_iX,m_iY;char beforeRevealed[216];bool* m_abRevealed;uint64_t m_revealedTeams;char afterRevealed[188];
 int getX()const{return m_iX;}
 int getY()const{return m_iY;}
 bool isRevealed(TeamTypes,bool=false)const;
 bool isAdjacentNonrevealed(TeamTypes)const;
 void setRevealed(TeamTypes team,bool value);
 void rawReveal(TeamTypes team,bool value){m_abRevealed[team]=value;if(value)m_revealedTeams|=uint64_t(1)<<team;else m_revealedTeams&=~(uint64_t(1)<<team);}
};
#pragma pack(pop)
struct CvMap {
 int width,height;bool wrapX,wrapY;
 std::vector<CvPlot> tiles;
 std::vector<unsigned char> flags;
 mutable long primaryReads,neighborReads;
 CvMap():width(0),height(0),wrapX(false),wrapY(false),primaryReads(0),neighborReads(0){}
 int numPlots()const{return width*height;}
 bool plotsInitialized()const{return !tiles.empty();}
 bool isPlot(int x,int y)const{return x>=0&&x<width&&y>=0&&y<height;}
 int plotNum(int x,int y)const{return y*width+x;}
 CvPlot* plotByIndex(int i)const{COUNT_READ(primaryReads);return const_cast<CvPlot*>(&tiles[i]);}
 CvPlot* plot(int x,int y)const{
  COUNT_READ(neighborReads);
  if(wrapX){x%=width;if(x<0)x+=width;}if(wrapY){y%=height;if(y<0)y+=height;}
  return isPlot(x,y)?const_cast<CvPlot*>(&tiles[plotNum(x,y)]):NULL;
 }
 void AI_rebuildExplorationFrontiers();
 const std::vector<int>& AI_explorationFrontier(TeamTypes)const;
 static void AI_noteRevealedPlotChanged(const CvPlot&,TeamTypes);
 const std::vector<int>& oldFrontier(TeamTypes)const;
 void create(int w,int h,bool wx,bool wy);
};
struct Game {int turn;int getGameTurn()const{return turn;}bool isDebugMode()const{return false;}};
struct Globals {
 Game game;CvMap worlds[NUM_MAPS];int current;
 const int* getPlotDirectionX()const{static int x[8]={0,1,1,1,0,-1,-1,-1};return x;}
 const int* getPlotDirectionY()const{static int y[8]={1,1,0,-1,-1,-1,0,1};return y;}
 CvMap& getMap(){return worlds[current];}Game& getGame(){return game;}
} GC;
struct MapSearchIndex {
 bool frontiersReady;std::vector<ExplorationFrontierCache> frontiers;
 MapSearchIndex():frontiersReady(false){}
};
typedef std::map<const CvMap*,MapSearchIndex> MapSearchIndices;
static MapSearchIndices* searchIndices=NULL;
struct MapExplorationFrontier {
 int turn;std::vector<int> plots;MapExplorationFrontier():turn(-1){}
};
struct OldSearchIndex {std::map<TeamTypes,MapExplorationFrontier> frontiers;};
static std::map<const CvMap*,OldSearchIndex> oldIndices;

// EXTRACTED_PRODUCTION_FUNCTIONS

bool CvPlot::isAdjacentNonrevealed(TeamTypes team)const{
 // Independent reference enumeration for the old scan, using its current map.
 for(int dy=-1;dy<=1;++dy)for(int dx=-1;dx<=1;++dx)if(dx||dy){
  const CvPlot* neighbor=GC.getMap().plot(getX()+dx,getY()+dy);
  if(neighbor&&!neighbor->isRevealed(team,false))return true;
 }return false;
}
void CvPlot::setRevealed(TeamTypes team,bool value){
 if(isRevealed(team,false)!=value){rawReveal(team,value);CvMap::AI_noteRevealedPlotChanged(*this,team);}
}
void CvMap::create(int w,int h,bool wx,bool wy){
 // Matches CvMap::uninit cache removal before replacing raw loaded plot state.
 if(searchIndices)searchIndices->erase(this);oldIndices.erase(this);
 width=w;height=h;wrapX=wx;wrapY=wy;tiles.resize(w*h);flags.assign(w*h*MAX_TEAMS,0);
 for(int i=0;i<numPlots();++i){tiles[i].m_iX=(short)(i%w);tiles[i].m_iY=(short)(i/w);tiles[i].m_abRevealed=(bool*)&flags[i*MAX_TEAMS];tiles[i].m_revealedTeams=0;}
 primaryReads=neighborReads=0;
}
static unsigned seed=9183;
static int rnd(int n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
static long comparisons=0;
static void check(int map,int team){
 GC.current=map;
 const std::vector<int>& before=GC.getMap().oldFrontier(team);
 const std::vector<int>& after=GC.getMap().AI_explorationFrontier(team);
 if(before!=after){fprintf(stderr,"Mismatch map=%d team=%d turn=%d old=%u new=%u\n",map,team,GC.game.turn,(unsigned)before.size(),(unsigned)after.size());exit(3);}
 assert(std::adjacent_find(after.begin(),after.end())==after.end());++comparisons;
}
static void checkAll(){int saved=GC.current;for(int m=0;m<NUM_MAPS;++m)for(int t=0;t<MAX_TEAMS;++t)check(m,t);GC.current=saved;}
static void regression(){
 assert(sizeof(CvPlot)==572&&offsetof(CvPlot,m_iX)==152&&offsetof(CvPlot,m_abRevealed)==372);
 GC.worlds[0].create(31,23,false,false);GC.worlds[1].create(17,11,true,false);
 GC.worlds[2].create(1,2,true,true);GC.worlds[3].create(1,1,false,false);
 for(int m=0;m<NUM_MAPS;++m){CvMap& map=GC.worlds[m];
  for(int i=0;i<map.numPlots();++i)for(int t=0;t<MAX_TEAMS;++t)map.tiles[i].rawReveal(t,rnd(3)!=0);
  map.AI_rebuildExplorationFrontiers();}
 // Changes before the first query must appear immediately, not one turn late.
 GC.worlds[0].tiles[0].setRevealed(0,true);GC.worlds[0].tiles[1].setRevealed(0,false);checkAll();
 CvMap& map=GC.worlds[0];GC.current=0;
 const std::vector<int> frozen=map.AI_explorationFrontier(0);
 map.tiles[32].setRevealed(0,!map.tiles[32].isRevealed(0,false));check(0,0);
 assert(map.AI_explorationFrontier(0)==frozen);
 ++GC.game.turn;checkAll();
 // No changes means zero plot visits even when the turn number advances.
 map.primaryReads=map.neighborReads=0;++GC.game.turn;map.AI_explorationFrontier(0);
#ifndef C2C_VERIFY_EXPLORATION_FRONTIER
 assert(map.primaryReads==0&&map.neighborReads==0);
#endif
 // Exactly the changed tile and its eight neighbors can need reevaluation.
 map.tiles[2].setRevealed(0,!map.tiles[2].isRevealed(0,false));map.primaryReads=0;
 ++GC.game.turn;map.AI_explorationFrontier(0);
#ifndef C2C_VERIFY_EXPLORATION_FRONTIER
 assert(map.primaryReads<=9);
#endif
 check(0,0);
 // Primitive Maps: forgetting prior to Cartography, then stopping forgetting;
 // obtaining the tech never automatically restores already forgotten plots.
 bool cartography=false;CvPlot& forgotten=map.tiles[100];forgotten.setRevealed(0,true);
 ++GC.game.turn;check(0,0);if(!cartography)forgotten.setRevealed(0,false);
 check(0,0);++GC.game.turn;check(0,0);assert(!forgotten.isRevealed(0,false));
 cartography=true;if(!cartography)forgotten.setRevealed(0,false);
 ++GC.game.turn;check(0,0);assert(!forgotten.isRevealed(0,false));
 forgotten.setRevealed(0,true);++GC.game.turn;check(0,0);assert(forgotten.isRevealed(0,false));
 // Inactive-map changes with identical coordinates must not dirty map zero.
 GC.current=0;GC.worlds[1].tiles[0].setRevealed(7,!GC.worlds[1].tiles[0].isRevealed(7,false));
 ++GC.game.turn;checkAll();
 for(int event=0;event<18000;++event){
  int m=rnd(NUM_MAPS),t=rnd(MAX_TEAMS);CvMap& world=GC.worlds[m];CvPlot& plot=world.tiles[rnd(world.numPlots())];
  GC.current=rnd(NUM_MAPS);bool original=plot.isRevealed(t,false);
  switch(event%5){
   case 0:plot.setRevealed(t,true);break;
   case 1:plot.setRevealed(t,false);break;
   case 2:plot.setRevealed(t,!original);plot.setRevealed(t,original);break;
   case 3:for(int n=0;n<40;++n)plot.setRevealed(t,(n%2)!=0);break;
   case 4:plot.setRevealed(t,original);break;
  }
  if(event%7==0)++GC.game.turn;
  check(m,t);check(m,t);
  if(event%97==0)checkAll();
 }
 // Bulk map trade/full reveal and full hide, while preserving an existing snapshot.
 for(int m=0;m<NUM_MAPS;++m){CvMap& world=GC.worlds[m];
  for(int i=0;i<world.numPlots();++i)world.tiles[i].setRevealed(3,true);
  check(m,3);++GC.game.turn;check(m,3);assert(world.AI_explorationFrontier(3).empty());
  for(int i=0;i<world.numPlots();++i)world.tiles[i].setRevealed(3,false);
  check(m,3);++GC.game.turn;check(m,3);assert(world.AI_explorationFrontier(3).empty());}
 // Same-size raw reload, different-size regeneration, and fresh team knowledge.
 for(int cycle=0;cycle<4;++cycle){for(int m=0;m<NUM_MAPS;++m){CvMap& world=GC.worlds[m];
  world.create(cycle%2?9:13,7,cycle%2!=0,m%2!=0);
  for(int i=0;i<world.numPlots();++i)for(int t=0;t<MAX_TEAMS;++t)world.tiles[i].rawReveal(t,rnd(2)!=0);
  world.AI_rebuildExplorationFrontiers();}checkAll();}
 printf("PASS %ld exact ordered-vector comparisons; 18000 reveal/hide events; 4 maps\n",comparisons);
 printf("PASS Primitive Maps forgetting/Cartography, frozen first-read snapshots, deduplication, zero scans without changes, <=9 dirty plots, wraps/edges, inactive maps and raw reload\n");
}

static volatile unsigned long sink=0;
static double frequency=0;
static double now(){LARGE_INTEGER time;QueryPerformanceCounter(&time);return (double)time.QuadPart/frequency;}
static void readExact(FILE* file,void* data,size_t size){if(fread(data,1,size,file)!=size){fprintf(stderr,"Truncated input\n");exit(2);}}
struct Change {int plot,team;Change(int p,int t):plot(p),team(t){}};
static std::vector<Change> events;
__declspec(noinline) static void oldCycle(){++GC.game.turn;for(int t=0;t<50;++t)sink+=GC.worlds[0].oldFrontier(t).size();}
__declspec(noinline) static void warmCycle(){++GC.game.turn;for(int t=0;t<50;++t)sink+=GC.worlds[0].AI_explorationFrontier(t).size();}
__declspec(noinline) static void eventCycle(){
 ++GC.game.turn;
 for(size_t i=0;i<events.size();++i){CvPlot& plot=GC.worlds[0].tiles[events[i].plot];plot.setRevealed(events[i].team,!plot.isRevealed(events[i].team,false));}
 for(int t=0;t<50;++t)sink+=GC.worlds[0].AI_explorationFrontier(t).size();
}
static double measure(void(*cycle)(),int repeats){double start=now();for(int i=0;i<repeats;++i)cycle();return (now()-start)*1000.0;}
static unsigned long frontierHash(){unsigned long hash=2166136261U;for(int t=0;t<MAX_TEAMS;++t){
 const std::vector<int>& plots=GC.worlds[0].AI_explorationFrontier(t);
 for(size_t i=0;i<plots.size();++i){hash=(hash^(unsigned)t)*16777619U;hash=(hash^(unsigned)plots[i])*16777619U;}}return hash;}
static void benchmark(const char* input,bool fiftyActive){
 FILE* file=fopen(input,"rb");assert(file);int h[6];readExact(file,h,sizeof(h));assert(h[2]==MAX_TEAMS&&h[3]==h[0]*h[1]);
 GC.current=0;GC.game.turn=0;CvMap& map=GC.worlds[0];map.create(h[0],h[1],h[4]!=0,h[5]!=0);
 readExact(file,&map.flags[0],map.flags.size());assert(fgetc(file)==EOF);fclose(file);
 for(int i=0;i<map.numPlots();++i)for(int t=0;t<MAX_TEAMS;++t)map.tiles[i].rawReveal(t,map.tiles[i].m_abRevealed[t]);
 if(fiftyActive)for(int i=0;i<map.numPlots();++i)for(int t=3;t<50;++t)map.tiles[i].rawReveal(t,map.tiles[i].m_abRevealed[t%3]);
 std::vector<unsigned char> original=map.flags;
 map.AI_rebuildExplorationFrontiers();checkAll();unsigned long originalHash=frontierHash();
 for(int t=0;t<50;++t){const std::vector<int>& frontier=map.AI_explorationFrontier(t);
  events.push_back(Change(frontier.empty()?17:frontier[0],t));events.push_back(Change(frontier.size()<2?18:frontier[1],t));}
 for(int i=0;i<3;++i){oldCycle();warmCycle();}std::copy(original.begin(),original.end(),map.flags.begin());
 LARGE_INTEGER f;QueryPerformanceFrequency(&f);frequency=(double)f.QuadPart;
 DWORD_PTR allowed=0,system=0;GetProcessAffinityMask(GetCurrentProcess(),&allowed,&system);DWORD_PTR chosen=allowed&(~allowed+1);if(chosen)SetThreadAffinityMask(GetCurrentThread(),chosen);
 printf("META plots=%d teams=50 repeats=1000 rounds=3 stride=%u fifty_active=%d hash=%lu\n",map.numPlots(),(unsigned)sizeof(CvPlot),fiftyActive?1:0,originalHash);fflush(stdout);
 printf("round,old_1000_ms,new_warm_1000_ms,new_events100_1000_ms,shared_init_once_ms,hash\n");
 for(int round=0;round<3;++round){
  double oldMs,warmMs;if(round%2==0){oldMs=measure(oldCycle,1000);warmMs=measure(warmCycle,1000);}else{warmMs=measure(warmCycle,1000);oldMs=measure(oldCycle,1000);}
  double eventMs=measure(eventCycle,1000);++GC.game.turn;checkAll();assert(frontierHash()==originalHash);
  double start=now();map.AI_rebuildExplorationFrontiers();double initMs=(now()-start)*1000.0;
  ++GC.game.turn;checkAll();assert(frontierHash()==originalHash);
  printf("%d,%.9f,%.9f,%.9f,%.9f,%lu\n",round,oldMs,warmMs,eventMs,initMs,originalHash);fflush(stdout);
 }
 printf("PASS identical vectors before/after 1000 Primitive Maps-style hide/reveal cycles; checksum=%lu\n",sink);
}
int main(int argc,char** argv){
 if(argc>1){benchmark(argv[1],argc>2);return 0;}
 regression();return 0;
}
