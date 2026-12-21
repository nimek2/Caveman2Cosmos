"""Actual old/new spawn enumeration and actual unit predicates/counts."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','b64f9ad96013cc3900d16a88c1116a95566924dc:Sources/CvGame.cpp'],cwd=ROOT).decode('utf-8')
new=(ROOT/'Sources/CvGame.cpp').read_text(encoding='utf-8')
plot=(ROOT/'Sources/CvPlot.cpp').read_text(encoding='utf-8')
utils=(ROOT/'Sources/CvGameCoreUtils.cpp').read_text(encoding='utf-8')
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#define PROFILE_EXTRA_FUNC()
#define PROFILE_FUNC()
#define FASSERT_NOT_NEGATIVE(x) assert(x>=0)
#define foreach_(decl,vec) for(size_t ix=0,fb=0;ix<(vec).size()&&!fb;++ix) for(bool once=true;once;once=false) for(decl=(vec)[ix];once&&(fb=1);once=false,fb=0)
typedef int PlayerTypes;typedef int TeamTypes;typedef int BonusTypes;typedef int FeatureTypes;typedef int TerrainTypes;typedef int TechTypes;
enum {MAX_PC_TEAMS=4,NO_TECH=-1,NO_PLAYER=-1,NO_TEAM=-1,NO_FEATURE=-1,NO_IMPROVEMENT=-1,GAMEOPTION_BARBARIAN_NONE=0,GAMEOPTION_ANIMAL_STAY_OUT=1};
static long unitReads=0,occupancyQueries=0,visibleQueries=0;
struct CvUnit {int owner,team;bool dead;bool isDead()const{++unitReads;return dead;}int getOwner()const{return owner;}int getTeam()const{return team;}};
typedef bool (*ConstPlotUnitFunc)(const CvUnit*,int,int,const CvUnit*);
bool PUF_isOtherPlayer(const CvUnit*,int,int,const CvUnit*);
struct CvPlot {
 int id,owner,improvement,latitude,rawLatitude,longitude,feature,terrain;bool category,city,hills,flat,fresh,peak,visible,condition;std::vector<CvUnit*> occupants;std::vector<int> bonuses;
 const std::vector<CvUnit*>& units()const{return occupants;}const void* headUnitNode()const{return occupants.empty()?NULL:this;}
 std::vector<const CvPlot*> rect(int,int)const{std::vector<const CvPlot*> r;r.push_back(this);return r;}
 int getOwner()const{return owner;}bool isOwned()const{return owner!=NO_PLAYER;}int getImprovementType()const{return improvement;}
 bool isCity(bool)const{return city;}bool isHills()const{return hills;}bool isFlatlands()const{return flat;}
 int getLatitude()const{return latitude;}int getLatitudeRaw()const{return rawLatitude;}int getLongitudeMinutes()const{return longitude;}
 bool isFreshWater()const{return fresh;}bool isAsPeak()const{return peak;}int getFeatureType()const{return feature;}int getTerrainType()const{return terrain;}
 bool hasMapResource(int b)const{return std::find(bonuses.begin(),bonuses.end(),b)!=bonuses.end();}
 int getBonusType()const{return bonuses.empty()?-1:bonuses[0];}
 bool isVisibleToCivTeam()const{++visibleQueries;return visible;}const CvPlot* getGameObject()const{return this;}
 int plotCount(ConstPlotUnitFunc,int=-1,int=-1,const CvUnit*=NULL,int=NO_PLAYER,int=NO_TEAM,ConstPlotUnitFunc=NULL,int=-1,int=-1,int=0)const;
 int plotCountUpTo(int,ConstPlotUnitFunc,int=-1,int=-1,const CvUnit*=NULL,int=NO_PLAYER,int=NO_TEAM,ConstPlotUnitFunc=NULL,int=-1,int=-1,int=0)const;
};
struct BoolExpr {bool evaluate(const CvPlot* p)const{return p->condition;}};
struct CvUnitInfo {bool wild,borders,improvements,cities;bool isWildAnimal()const{return wild;}bool canAnimalIgnoresBorders()const{return borders;}bool canAnimalIgnoresImprovements()const{return improvements;}bool canAnimalIgnoresCities()const{return cities;}};
struct CvSpawnInfo {
 int rate,prereq,obsolete,start,end,player,minLat,maxLat,minLon,maxLon;bool barbarian,peaks,hills,flat,fresh,notView,neutral,absLat,expression;
 std::vector<int> terrain,features,bonuses,featureTerrain;BoolExpr expr;
 int getRateOverride()const{return rate;}bool getTreatAsBarbarian()const{return barbarian;}int getPrereqTech()const{return prereq;}int getObsoleteTech()const{return obsolete;}
 int getStartDate()const{return start;}int getEndDate()const{return end;}int getUnitType()const{return 0;}
 const std::vector<int>& getTerrain()const{return terrain;}const std::vector<int>& getFeatures()const{return features;}const std::vector<int>& getBonuses()const{return bonuses;}const std::vector<int>& getFeatureTerrain()const{return featureTerrain;}
 bool getPeaks()const{return peaks;}bool getHills()const{return hills;}bool getFlatlands()const{return flat;}bool getFreshWaterOnly()const{return fresh;}bool getNotInView()const{return notView;}bool getNeutralOnly()const{return neutral;}bool getLatitudeAbs()const{return absLat;}
 int getPlayer()const{return player;}int getMinLatitude()const{return minLat;}int getMaxLatitude()const{return maxLat;}int getMinLongitude()const{return minLon;}int getMaxLongitude()const{return maxLon;}
 const BoolExpr* getSpawnCondition()const{return expression?&expr:NULL;}
};
struct Team {bool alive,tech[4];bool isAlive()const{return alive;}bool isHasTech(int t)const{return t>=0&&tech[t];}} teams[4];
#define GET_TEAM(i) teams[i]
static std::vector<CvPlot> tiles;
struct Map {int numPlots()const{return tiles.size();}CvPlot* plotByIndex(int i)const{return &tiles[i];}};
struct Game {bool options[2];int year;bool isOption(int i)const{return options[i];}int getTurnYear(int)const{return year;}int getGameTurn()const{return 0;}};
struct Globals {Map map;Game game;CvUnitInfo unit;Map& getMap(){return map;}Game& getGame(){return game;}const CvUnitInfo& getUnitInfo(int)const{return unit;}}GC;
bool isMapCategory(const CvPlot& p,const CvUnitInfo&){return p.category;}
namespace algo {template<class T>bool any_of_equal(const std::vector<T>& a,T value){return std::find(a.begin(),a.end(),value)!=a.end();}}
'''
fixture=fixture.replace('const CvUnit*=NULL','const CvUnit* =NULL')
fixture+=function(utils,'bool PUF_isOtherPlayer(')+'\n'
fixture+=function(plot,'int CvPlot::plotCount(')+'\n'+function(plot,'int CvPlot::plotCountUpTo(')+'\n'
fixture+=function(old,'void enumSpawnPlots(').replace('enumSpawnPlots(','legacySpawnPlots(')+'\n'
fixture+=function(new,'void enumSpawnPlots(').replace('enumSpawnPlots(','updatedSpawnPlots(')+'\n'
fixture+=r'''
static unsigned seed=19;int rnd(int n){seed=1664525U*seed+1013904223U;return (seed>>8)%n;}
int main(){long oldReads=0,newReads=0,oldVisibility=0,newVisibility=0;CvUnit units[64];
 for(int trial=0;trial<30000;++trial){
  for(int i=0;i<64;++i){units[i].owner=rnd(4);units[i].team=rnd(4);units[i].dead=rnd(5)==0;}
  tiles.assign(1+rnd(64),CvPlot());for(size_t i=0;i<tiles.size();++i){CvPlot& p=tiles[i];p.id=i;p.owner=rnd(5)-1;p.improvement=rnd(3)-1;p.latitude=rnd(91);p.rawLatitude=rnd(181)-90;p.longitude=rnd(360)*60;p.feature=rnd(5)-1;p.terrain=rnd(4);p.category=rnd(5)!=0;p.city=rnd(8)==0;p.hills=rnd(3)==0;p.flat=!p.hills&&rnd(3)!=0;p.fresh=rnd(3)==0;p.peak=rnd(8)==0;p.visible=rnd(3)==0;p.condition=rnd(4)!=0;for(int j=0,n=rnd(6);j<n;++j)p.occupants.push_back(&units[rnd(64)]);for(int j=0,n=rnd(4);j<n;++j)p.bonuses.push_back(rnd(4));}
  for(int i=0;i<4;++i){teams[i].alive=rnd(3)!=0;for(int t=0;t<4;++t)teams[i].tech[t]=rnd(2)!=0;}
  GC.game.options[0]=rnd(9)==0;GC.game.options[1]=rnd(2)!=0;GC.game.year=rnd(200)-100;GC.unit.wild=rnd(2)!=0;GC.unit.borders=rnd(2)!=0;GC.unit.improvements=rnd(2)!=0;GC.unit.cities=rnd(2)!=0;
  CvSpawnInfo s;s.rate=rnd(8);s.prereq=rnd(5)-1;s.obsolete=rnd(5)-1;s.start=-90;s.end=90;s.player=rnd(4);s.minLat=-40;s.maxLat=65;s.minLon=rnd(360);s.maxLon=rnd(360);s.barbarian=rnd(2);s.peaks=rnd(2);s.hills=rnd(2);s.flat=rnd(2);s.fresh=rnd(3)==0;s.notView=rnd(2);s.neutral=rnd(2);s.absLat=rnd(2);s.expression=rnd(2);
  for(int i=0;i<4;++i){if(rnd(2))s.terrain.push_back(i);if(rnd(2))s.features.push_back(i);if(rnd(2))s.bonuses.push_back(i);if(rnd(2))s.featureTerrain.push_back(i);}
  std::vector<CvPlot*> before,after;unitReads=visibleQueries=0;legacySpawnPlots(s,&before);oldReads+=unitReads;oldVisibility+=visibleQueries;unitReads=visibleQueries=0;updatedSpawnPlots(s,&after);newReads+=unitReads;newVisibility+=visibleQueries;assert(before==after);
 }
 assert(newReads<oldReads&&newVisibility==oldVisibility);
 printf("PASS 30000 actual old/new spawn candidate lists and order; native map resources, dead/foreign units, tech/date gates, longitude wrap, borders, visibility and expressions; unit reads %ld -> %ld. No RNG code changed.\n",oldReads,newReads);
}
'''
compile_and_run(fixture,'spawn_filter_order')
