"""Actual source index and religion turn against the original algorithm/RNG."""
from NativeRegression import ROOT,function,compile_and_run
import subprocess,struct

city=(ROOT/'Sources/CvCity.cpp').read_text('latin1')
reference=subprocess.check_output(['git','show','dc034453e66f669cace4d6cbd72a599f462ee036:Sources/CvCity.cpp'],cwd=ROOT).decode('latin1')
assert 'ReligionSourceIndex::remove(this);' in function(city,'void CvCity::uninit(')
assert 'ReligionSourceIndex::reset();' in function(city,'void CvCity::read(')
game_uninit=function((ROOT/'Sources/CvGame.cpp').read_text('latin1'),'void CvGame::uninit(')
assert game_uninit.index('FaunaMultitask::shutdown();') < game_uninit.index('ReligionSourceIndex::reset();')
def plain(t):return '\n'.join(x for x in t.splitlines() if not x.lstrip().startswith(('#include','#pragma once')))

stub=r'''
#include <vector>
#include <map>
#include <algorithm>
#include <string>
#include <utility>
#include <cstdio>
#include <cassert>
#include <cstdint>
#include <cstdlib>
typedef int PlayerTypes;typedef int ReligionTypes;typedef int BuildingTypes;typedef int MapTypes;
const int MAX_PLAYERS=4,NO_PLAYER=-1,MODDERGAMEOPTION_RELIGION_DECAY=0,MODDERGAMEOPTION_MULTIPLE_RELIGION_SPREAD=1;
const int FLTA_INDEX_MASK=(1<<13)-1;
#define PROFILE_EXTRA_FUNC()
#define FASSERT_BOUNDS(a,b,c) assert((c)>=(a)&&(c)<(b))
#define foreach_(decl,range) for(decl : (range))
HEADER
int currentMap=0,connections=0;unsigned checks=0;bool links[24][24];
void require(bool v){++checks;assert(v);}
struct CvCity {
 union {int id;int m_iID;};int owner,x,y,index,raw[8];int* m_paiReligionInfluence;bool has[8];std::vector<int> buildings;
 CvCity():owner(0),id(0),x(0),y(0),index(0),m_paiReligionInfluence(raw){for(int r=0;r<8;++r){raw[r]=0;has[r]=false;}}
 int getOwner()const{return owner;}int getID()const{return id;}int getTeam()const{return owner;}
 int getX()const{return x;}int getY()const{return y;}int getReligionCount()const{int n=0;for(int r=0;r<8;++r)n+=has[r];return n;}
 bool isHasReligion(int r)const{return has[r];}uint32_t getReligionInfluence(int)const;void changeReligionInfluence(int,int);void setID(int);
 bool isConnectedTo(const CvCity* t)const{++connections;return links[index][t->index];}
 const std::vector<int>& getHasBuildings()const{return buildings;}
 void setHasReligion(int r,bool value,bool,bool){if(has[r]!=value){has[r]=value;changeReligionInfluence(r,value?1:-1);}}
 void changeHasBuilding(int b,bool){buildings.erase(std::remove(buildings.begin(),buildings.end(),b),buildings.end());changeReligionInfluence(b%4,-1);}
 void oldReligion();void newReligion();
};CvCity pool[24];
struct Player {bool alive,noSpread;int state,spread;std::vector<CvCity*> towns[2];
 Player():alive(true),noSpread(false),state(0),spread(0){}
 bool isAlive()const{return alive;}const std::vector<CvCity*>&cities()const{return towns[currentMap];}
 int getStateReligion()const{return state;}bool isNoNonStateReligionSpread()const{return noSpread;}
 int getReligionSpreadRate()const{return spread;}} players[4];
#define GET_PLAYER(p) players[p]
struct Team {bool war[4];bool isAtWar(int p)const{return war[p];}} teams[4];
#define GET_TEAM(p) teams[p]
struct CvGame {bool decay,multiple,founded[8];unsigned seed;CvCity* holy[8];std::vector<std::pair<int,std::string> > trace;
 bool isModderGameOption(int i)const{return i==0?decay:multiple;}bool isReligionFounded(int r)const{return founded[r];}
 CvCity*getHolyCity(int r)const{return holy[r];}int getGameSpeedType()const{return 0;}
 int getSorenRandNum(int n,const char*label){assert(n>0);seed=1664525*seed+1013904223;trace.push_back(std::make_pair(n,std::string(label)));return(seed>>8)%n;}
} game;
struct Map {int getType()const{return currentMap;}int maxPlotDistance()const{return 64;}};
struct Religion {int factor;int getSpreadFactor()const{return factor;}};
struct Building {int r;int getPrereqReligion()const{return r;}};
struct Speed {int getSpeedPercent()const{return 100;}};
struct Globals {int religions;Religion info[8];Building b[4];Map map;Speed speed;
 Globals():religions(4){for(int i=0;i<8;++i)info[i].factor=1+17*i;for(int i=0;i<4;++i)b[i].r=i;}
 CvGame&getGame(){return game;}int getNumReligionInfos()const{return religions;}Map&getMap(){return map;}
 const Religion&getReligionInfo(int r)const{return info[r];}const Building&getBuildingInfo(int b)const{return this->b[b];}
 int getRELIGION_SPREAD_RAND()const{return 1000;}int getRELIGION_SPREAD_DISTANCE_DIVISOR()const{return 100;}
 const Speed&getGameSpeedInfo(int)const{return speed;}
} GC;
int plotDistance(int x,int y,int a,int b){const int dx=abs(x-a),dy=abs(y-b);return std::max(dx,dy)+std::min(dx,dy)/2;}
int getModifiedIntValue(int value,int percent){return value*(100+percent)/100;}
IMPLEMENTATION
METHODS
unsigned setupState=477;unsigned next(){setupState=1664525*setupState+1013904223;return setupState;}
void sortCities(){for(int p=0;p<4;++p)for(int m=0;m<2;++m)std::sort(players[p].towns[m].begin(),players[p].towns[m].end(),[](const CvCity*a,const CvCity*b){return(a->id&FLTA_INDEX_MASK)<(b->id&FLTA_INDEX_MASK);});}
void verifyIndex(){for(int m=0;m<2;++m){currentMap=m;for(int r=0;r<GC.religions;++r){std::vector<CvCity*> expected;
 for(int p=0;p<4;++p)for(size_t i=0;i<players[p].towns[m].size();++i)if(players[p].towns[m][i]->getReligionInfluence(r)>0)expected.push_back(players[p].towns[m][i]);
 const std::vector<ReligionSourceIndex::Source>& actual=ReligionSourceIndex::cities(r);require(actual.size()==expected.size());for(size_t i=0;i<expected.size();++i)require(actual[i].city==expected[i]);}}}
struct Snapshot {int raw[24][8];bool has[24][8];std::vector<int> buildings[24];};
Snapshot save(){Snapshot s;for(int i=0;i<24;++i){for(int r=0;r<8;++r){s.raw[i][r]=pool[i].raw[r];s.has[i][r]=pool[i].has[r];}s.buildings[i]=pool[i].buildings;}return s;}
void restore(const Snapshot&s){ReligionSourceIndex::reset();for(int i=0;i<24;++i){for(int r=0;r<8;++r){pool[i].raw[r]=s.raw[i][r];pool[i].has[r]=s.has[i][r];}pool[i].buildings=s.buildings[i];}}
void same(const Snapshot&s){for(int i=0;i<24;++i){for(int r=0;r<8;++r){require(pool[i].raw[r]==s.raw[i][r]);require(pool[i].has[r]==s.has[i][r]);}require(pool[i].buildings==s.buildings[i]);}}
int main(){for(int i=0;i<24;++i){CvCity&c=pool[i];const int map=i/12;c.index=i;c.owner=(i%12)/3;c.id=((i%3==0?3:1)<<13)+(i%3);players[c.owner].towns[map].push_back(&c);}sortCities();
 unsigned __int64 comparisons=0,oldConnections=0,newConnections=0;
 for(int trial=0;trial<3000;++trial){GC.religions=4;currentMap=trial%2;game.decay=(trial&1)!=0;game.multiple=(trial&2)!=0;
 for(int p=0;p<4;++p){players[p].alive=next()%4!=0;players[p].state=next()%4;players[p].noSpread=next()%3==0;players[p].spread=(int)(next()%80)-40;for(int j=0;j<4;++j)teams[p].war[j]=next()%3==0;}
 for(int r=0;r<4;++r){game.founded[r]=next()%5!=0;game.holy[r]=next()%3==0?NULL:&pool[next()%24];}
 for(int i=0;i<24;++i){pool[i].x=next()%60;pool[i].y=next()%40;pool[i].buildings.clear();for(int r=0;r<8;++r){pool[i].raw[r]=(int)(next()%15)-3;pool[i].has[r]=next()%3==0;}for(int r=0;r<4;++r)if(pool[i].has[r])pool[i].buildings.push_back(r);for(int j=0;j<24;++j)links[i][j]=next()%3!=0;}
 const Snapshot initial=save();const unsigned seed=next();CvCity& target=pool[(trial%12)+currentMap*12];
 game.seed=seed;game.trace.clear();connections=0;ReligionSourceIndex::reset();target.oldReligion();oldConnections+=connections;const int originalConnections=connections;const unsigned endSeed=game.seed;const std::vector<std::pair<int,std::string> > trace=game.trace;const Snapshot expected=save();
 restore(initial);game.seed=seed;game.trace.clear();connections=0;target.newReligion();newConnections+=connections;require(connections<=originalConnections);require(game.seed==endSeed);require(game.trace==trace);same(expected);++comparisons;verifyIndex();}
 for(int step=0;step<500;++step){currentMap=step%2;CvCity&c=pool[currentMap*12+(next()%12)];c.changeReligionInfluence(next()%GC.religions,(int)(next()%11)-5);if(step%17==0){c.setID((c.id&FLTA_INDEX_MASK)+((2+step)<<13));sortCities();}verifyIndex();}
 currentMap=0;CvCity& shifted=pool[0];shifted.setID((2<<13)+7);sortCities();verifyIndex();
 // Erase while a different map is active; reused city address and owner/slot.
 CvCity& moved=pool[1];const int oldOwner=moved.owner;currentMap=1;ReligionSourceIndex::remove(&moved);
 std::vector<CvCity*>& oldList=players[oldOwner].towns[0];oldList.erase(std::remove(oldList.begin(),oldList.end(),&moved),oldList.end());
 currentMap=0;moved.owner=3;moved.id=(4<<13)+9;for(int r=0;r<8;++r)moved.raw[r]=0;players[3].towns[0].push_back(&moved);moved.changeReligionInfluence(2,6);sortCities();verifyIndex();
 // Direct influence-array load invalidates all maps; a growing XML catalog is lazy-safe.
 ReligionSourceIndex::reset();pool[3].raw[0]=77;verifyIndex();GC.religions=5;pool[3].changeReligionInfluence(4,2);verifyIndex();ReligionSourceIndex::reset();verifyIndex();
 unsigned __int64 result[]={comparisons,oldConnections,newConnections,checks};FILE*f=fopen("religion-source-results.bin","wb");fwrite(result,sizeof(result),1,f);fclose(f);
 puts("PASS original/indexed religion turn, exact RNG traces, decay/spread flags, self source, bounds/ties, lifecycle, negative influence, two maps, ID reuse/order, load and XML count changes");}
'''
methods='\n'.join([function(city,'uint32_t CvCity::getReligionInfluence('),function(city,'void CvCity::changeReligionInfluence('),function(city,'void CvCity::setID('),function(reference,'void CvCity::doReligion(').replace('CvCity::doReligion','CvCity::oldReligion',1),function(city,'void CvCity::doReligion(').replace('CvCity::doReligion','CvCity::newReligion',1)])
stub=stub.replace('HEADER',plain((ROOT/'Sources/ReligionSourceIndex.h').read_text())).replace('IMPLEMENTATION',plain((ROOT/'Sources/ReligionSourceIndex.inl').read_text())).replace('METHODS',methods)
compile_and_run(stub,'religion_source_index','x86')
print('Whole-turn comparisons, original connections, indexed connections, assertions:',struct.unpack('<4Q',(ROOT/'Build/NativeAIRegression/religion-source-results.bin').read_bytes()))
