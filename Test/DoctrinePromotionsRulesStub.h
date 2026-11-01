// Minimal SDK boundary for running the unmodified production doctrine rules.
// Use the current option-change guard; travel-cache invalidation is an external boundary.
#include "UnitTravelConnectivity.h"
namespace UnitTravelConnectivity { void invalidate() {} }
#include <cassert>
#include <cstdio>
#include <cstring>
#include <cstdarg>
#include <climits>
#include <string>
#include <map>
#include <set>
#include <vector>
#include <algorithm>
typedef int PromotionTypes; typedef int BuildingTypes; typedef int UnitCombatTypes;
typedef int FeatureTypes; typedef int DomainTypes; typedef int UnitTypes;
typedef int GameOptionTypes; typedef int PlayerTypes;
const int NO_PROMOTION=-1,NO_BUILDING=-1,NO_FEATURE=-1,DOMAIN_LAND=0,DOMAIN_SEA=1,DOMAIN_AIR=2;
const int GAMEOPTION_COMBAT_MILITARY_DOCTRINES=1,MAX_PLAYERS=2,REMAPPED_CLASS_TYPE_GAMEOPTIONS=0;
const int MIN_INT=INT_MIN;
#define foreach_(decl,values) for(size_t each=0;each<(values).size();++each) for(bool once=true;once;) for(decl=(values)[each];once;once=false)
struct CvTaggedSaveFormatWrapper {bool tagged,present;bool isUsingTaggedFormat()const{return tagged;}bool hasSavedClassEnumValue(int,int)const{return present;}};
struct CvGame {bool on,final;CvGame():on(true),final(true){}bool isOption(int)const{return on;}bool isFinalInitialized()const{return final;}void setOption(GameOptionTypes,bool);};
struct CvInitCore {CvGame*game;bool m_bDoctrinePromotionsMissingFromSave;void setOption(int,bool on){game->on=on;}void readDoctrinePromotionsOption(CvTaggedSaveFormatWrapper&);};
namespace PromotionApply { enum flags { Free=1 }; }
namespace PromotionRequirements { enum flags { None=0,ForStatus=1,ForFree=2,Battlefield=4 }; }
class CvString:public std::string {
public:
 CvString(const char*s=""):std::string(s){} CvString(const std::string&s):std::string(s){}
 void Format(const char*f,...){char b[256];va_list a;va_start(a,f);vsprintf(b,f,a);va_end(a);assign(b);}
};
struct FakeInfo { std::string type;const char*getType()const{return type.c_str();}int getAllCityDefenseModifier()const{return type=="BUILDING_DOCTRINE_TRENCH"?10:0;} };
struct FakeGlobals {
 CvGame game;CvInitCore init;FakeGlobals(){init.game=&game;}CvGame&getGame(){return game;}CvInitCore&getInitCore(){return init;}
 mutable int lookups;
 std::map<std::string,int> ids;std::vector<FakeInfo> promos,buildings,features;
 int getInfoTypeForString(const char*s)const{++lookups;std::map<std::string,int>::const_iterator i=ids.find(s);return i==ids.end()?-1:i->second;}
 int getNumPromotionInfos()const{return (int)promos.size();} int getNumBuildingInfos()const{return (int)buildings.size();}
 const FakeInfo& getPromotionInfo(int p)const{return promos[p];}const FakeInfo& getBuildingInfo(int p)const{return buildings[p];}const FakeInfo& getFeatureInfo(int p)const{return features[p];}
 void info(std::vector<FakeInfo>&v,const std::string&s){FakeInfo i;i.type=s;ids[s]=(int)v.size();v.push_back(i);}
} GC;
struct CvCity {int owner;bool trench;CvCity(int p=0):owner(p),trench(false){}int getOwner()const{return owner;}bool isActiveBuilding(int b)const{return trench&&GC.getBuildingInfo(b).type=="BUILDING_DOCTRINE_TRENCH";}};
struct CvPlot {CvCity*city;CvPlot(CvCity*c=NULL):city(c){}const CvCity*getPlotCity()const{return city;}};
class CvUnit;
namespace StackPromotions {
 bool exact=true;int planningScores=0;bool enabled(){return true;}
 struct EvaluationScope {bool previous;EvaluationScope(bool value):previous(exact){exact=value;}~EvaluationScope(){exact=previous;}};
}
struct FakePlayer {
 mutable int valuations;
 bool alive;int defence;std::vector<CvCity*>towns;std::vector<CvUnit*>troops;FakePlayer():alive(true),defence(0){}bool isAlive()const{return alive;}const std::vector<CvCity*>&cities()const{return towns;}const std::vector<CvUnit*>&units()const{return troops;}void changeCityDefenseModifier(int delta){defence+=delta;}void invalidateDefensivePostCandidates(){}
 std::set<int> schools,available;std::map<int,int> values;
 int getBuildingCount(int b)const{return schools.count(b)?1:0;}
 bool canConstruct(int b,bool,bool,bool)const{return available.count(b)!=0;}
 int AI_promotionValue(int p,int,const CvUnit*,int)const{++valuations;if(!StackPromotions::exact)++StackPromotions::planningScores;std::map<int,int>::const_iterator i=values.find(p);return i==values.end()?1:i->second;}
} players[2];
typedef FakePlayer CvPlayerAI;
#define GET_PLAYER(p) players[p]
class CvUnit {
public:
 int owner,domain,primaryCombat,type,xp,level,modifierBalance;CvPlot* location;
 bool temporary,dead,npc,animal,hominid,fighting,cargo,human,automatic,commander,commodore;
 std::set<int> promotions,combats;
 CvUnit():owner(0),domain(DOMAIN_LAND),primaryCombat(0),type(2),xp(7),level(2),modifierBalance(0),location(NULL),temporary(false),dead(false),npc(false),animal(false),hominid(false),fighting(true),cargo(false),human(true),automatic(false),commander(false),commodore(false){}
 int getExperience()const{return xp;}int experienceNeeded()const{return level*level+1;}
 int getOwner()const{return owner;}int getDomainType()const{return domain;}int getUnitCombatType()const{return primaryCombat;}int getUnitType()const{return type;}int AI_getUnitAIType()const{return 0;}
 const CvPlot*plot()const{return location;}bool isHasUnitCombat(int c)const{return c==primaryCombat||combats.count(c)!=0;}
 bool isHasPromotion(int p)const{return promotions.count(p)!=0;}bool isTempUnit()const{return temporary;}bool isDead()const{return dead;}bool isNPC()const{return npc;}bool isAnimal()const{return animal;}bool isHominid()const{return hominid;}bool canFight()const{return fighting;}bool isCargo()const{return cargo;}bool isHuman()const{return human;}bool isAutoPromoting()const{return automatic;}bool isCommander()const{return commander;}bool isCommodore()const{return commodore;}
 bool canAcquirePromotion(int p,PromotionRequirements::flags f)const;
 int getNextOwnedPromotion(int p)const{std::set<int>::const_iterator i=promotions.upper_bound(p);return i==promotions.end()?NO_PROMOTION:*i;}
 void processPromotion(int,bool adding,bool=false){assert(GC.getGame().on);modifierBalance+=adding?1:-1;}
 void setHasPromotion(int p,bool adding,PromotionApply::flags){if(adding)promotions.insert(p);else promotions.erase(p);}
};
