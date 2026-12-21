"""Execute both complete religion turns; compare events and exact RNG calls."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

old = subprocess.check_output(['git', 'show', '2dd115d8e:Sources/CvCity.cpp'], cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvCity.cpp').read_text(encoding='latin1')
fixture = r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <vector>
#include <utility>
#include <cstring>
#define PROFILE_EXTRA_FUNC()
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
typedef int ReligionTypes;typedef int PlayerTypes;typedef int BuildingTypes;
enum { MAX_PLAYERS=4, RELIGIONS=7, CITIES=24,
 MODDERGAMEOPTION_RELIGION_DECAY=0, MODDERGAMEOPTION_MULTIPLE_RELIGION_SPREAD=1 };
static int connections=0;
bool links[CITIES][CITIES];
struct CvCity;
struct Player {
 bool alive,noSpread;int stateReligion,spreadRate;std::vector<CvCity*> list;
 bool isAlive()const{return alive;}bool isNoNonStateReligionSpread()const{return noSpread;}
 int getStateReligion()const{return stateReligion;}int getReligionSpreadRate()const{return spreadRate;}
 const std::vector<CvCity*>& cities()const{return list;}
} players[MAX_PLAYERS];
#define GET_PLAYER(p) players[p]
struct Team {bool war[MAX_PLAYERS];bool isAtWar(int t)const{return war[t];}} teams[MAX_PLAYERS];
#define GET_TEAM(t) teams[t]
struct CvGame {
 bool decay,multiple,founded[RELIGIONS];CvCity* holy[RELIGIONS];unsigned seed;
 std::vector<std::pair<int,const char*> > draws;
 bool isModderGameOption(int k)const{return k==0?decay:multiple;}
 bool isReligionFounded(int r)const{return founded[r];}
 CvCity* getHolyCity(int r)const{return holy[r];}int getGameSpeedType()const{return 0;}
 int getSorenRandNum(int bound,const char* why){assert(bound>0);draws.push_back(std::make_pair(bound,why));seed=seed*1664525U+1013904223U;return (seed>>8)%bound;}
};
struct Religion {int factor;int getSpreadFactor()const{return factor;}};
struct Building {int religion;int getPrereqReligion()const{return religion;}};
struct Speed {int percent;int getSpeedPercent()const{return percent;}};
struct Map {int distance;int maxPlotDistance()const{return distance;}};
struct Globals {
 CvGame game;Religion religions[RELIGIONS];Building buildings[14];Speed speed;Map map;
 CvGame& getGame(){return game;}int getNumReligionInfos()const{return RELIGIONS;}
 const Religion& getReligionInfo(int r)const{return religions[r];}
 const Building& getBuildingInfo(int b)const{return buildings[b];}
 const Speed& getGameSpeedInfo(int)const{return speed;}
 Map& getMap(){return map;}int getRELIGION_SPREAD_RAND()const{return 1000;}
 int getRELIGION_SPREAD_DISTANCE_DIVISOR()const{return 20;}
} GC;
int plotDistance(int x,int y,int xx,int yy){return std::max(abs(x-xx),abs(y-yy));}
int getModifiedIntValue(int base,int modifier){return base*(100+modifier)/100;}
struct CvCity {
 int id,owner,x,y,influence[RELIGIONS];bool religions[RELIGIONS];
 std::vector<int> buildings,events;
 int getOwner()const{return owner;}int getTeam()const{return owner;}
 int getX()const{return x;}int getY()const{return y;}
 int getReligionCount()const{int n=0;for(int r=0;r<RELIGIONS;++r)n+=religions[r];return n;}
 bool isHasReligion(int r)const{return religions[r];}
 int getReligionInfluence(int r)const{return std::max(0,influence[r]);}
 bool isConnectedTo(const CvCity* c)const{++connections;return links[id][c->id];}
 const std::vector<int>& getHasBuildings()const{return buildings;}
 void setHasReligion(int r,bool value,bool,bool){religions[r]=value;events.push_back(r*2+value);}
 void changeHasBuilding(int b,bool value){assert(!value);buildings.erase(std::remove(buildings.begin(),buildings.end(),b),buildings.end());}
 void beforeReligion();void doReligion();
};
'''
fixture += function(old, 'void CvCity::doReligion()').replace('CvCity::doReligion', 'CvCity::beforeReligion')+'\n'
fixture += function(new, 'void CvCity::doReligion()')+r'''
unsigned randomState=8271;int rnd(int n){randomState=randomState*1664525U+1013904223U;return (randomState>>8)%n;}
int main(){long beforeCalls=0,afterCalls=0;CvCity city[CITIES];
 for(int p=0;p<MAX_PLAYERS;++p)for(int c=p;c<CITIES;c+=MAX_PLAYERS)players[p].list.push_back(&city[c]);
 for(int b=0;b<14;++b)GC.buildings[b].religion=b%RELIGIONS;
 for(int trial=0;trial<10000;++trial){
  GC.game.decay=rnd(2);GC.game.multiple=rnd(2);GC.speed.percent=25+rnd(400);GC.map.distance=10+rnd(150);
  for(int p=0;p<MAX_PLAYERS;++p){players[p].alive=rnd(5)!=0;players[p].noSpread=rnd(4)==0;players[p].stateReligion=rnd(RELIGIONS+1)-1;players[p].spreadRate=rnd(301)-150;
   for(int t=0;t<MAX_PLAYERS;++t)teams[p].war[t]=rnd(3)==0;}
  for(int r=0;r<RELIGIONS;++r){GC.game.founded[r]=rnd(4)!=0;GC.game.holy[r]=rnd(4)?&city[rnd(CITIES)]:NULL;GC.religions[r].factor=rnd(80);}
  for(int c=0;c<CITIES;++c){CvCity& v=city[c];v.id=c;v.owner=c%MAX_PLAYERS;v.x=rnd(100);v.y=rnd(100);v.events.clear();v.buildings.clear();
   for(int b=0;b<14;++b)if(rnd(3)==0)v.buildings.push_back(b);
   for(int r=0;r<RELIGIONS;++r){v.influence[r]=rnd(5)?0:rnd(101)-10;v.religions[r]=rnd(4)==0;}
   for(int d=0;d<CITIES;++d)links[c][d]=rnd(3)!=0;}
  CvCity& target=city[rnd(CITIES)];CvCity initial=target;unsigned seed=randomState;
  GC.game.seed=seed;GC.game.draws.clear();connections=0;target.beforeReligion();beforeCalls+=connections;
  CvCity expected=target;unsigned expectedSeed=GC.game.seed;std::vector<std::pair<int,const char*> > expectedDraws=GC.game.draws;
  target=initial;GC.game.seed=seed;GC.game.draws.clear();connections=0;target.doReligion();afterCalls+=connections;
  assert(expectedSeed==GC.game.seed&&expectedDraws.size()==GC.game.draws.size());
  for(size_t d=0;d<expectedDraws.size();++d){assert(expectedDraws[d].first==GC.game.draws[d].first);assert(strcmp(expectedDraws[d].second,GC.game.draws[d].second)==0);}
  for(int r=0;r<RELIGIONS;++r)assert(expected.religions[r]==target.religions[r]);
  assert(expected.events==target.events&&expected.buildings==target.buildings);
 }
 assert(afterCalls<beforeCalls);
 printf("PASS 10000 complete religion turns: identical spread, decay, buildings, event and RNG sequences; connectivity queries %ld -> %ld\n",beforeCalls,afterCalls);
}
'''
compile_and_run(fixture, 'religion_connectivity_preflight')
