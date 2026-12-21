#include <algorithm>
#include <cassert>
#include <climits>
#include <cmath>
#include <cstdio>
#include <cstring>
#include "SmartPython.h"

#define PROFILE_EXTRA_FUNC()
#define PROFILE_FUNC()
#define FAssert(a) assert(a);
#define MAX_INT INT_MAX
#define MAX_RESEARCH_RATE_VALUE 500000
#define GET_PLAYER(i) players[i]
#define GET_TEAM(i) teams[i]
#define PYEventModule "CvEventInterface"
using TechTypes=int;
using PlayerTypes=int;
using TeamTypes=int;
using BuildingTypes=int;
using PromotionTypes=int;
enum { NO_TECH=-1, MAX_PLAYERS=51, MAX_PC_TEAMS=40, MAX_PC_PLAYERS=40,
       GAMEOPTION_TECH_DIFFUSION, GAMEOPTION_TECH_WIN_FOR_LOSING,
       GAMEOPTION_TECH_NO_HANDICAPS_FOR_HUMANS, COMMERCE_RESEARCH,
       MIN_TOL_FALSE_RESEARCH=-2, PYGameModule, PYBugOptionsModule };
int trades=0;
bool connected=true;
int calls=0, alive=42, percent=90, progress=0, scoresRead=0, logs=0, reads=0;
bool diffusion=true, known=true, teamGame=false, flexible=true, profile=false;
struct LARGE_INTEGER { long long QuadPart; };
long long tick=0;
bool QueryPerformanceCounter(LARGE_INTEGER* t){t->QuadPart=++tick;return true;}
bool QueryPerformanceFrequency(LARGE_INTEGER* t){t->QuadPart=1000;return true;}
bool getBugOptionBOOL(const char*,bool){return profile;}
namespace logging {
    void logMsg(const char* file,const char*,...){if (!strcmp(file,"PythonTurns.log")) ++logs;}
}
namespace Cy {
    struct Args {
        int n=0,id=-1;
        Args()=default;
        Args(const char*,int){}
        Args& operator<<(int a){if(!n++)id=a;return *this;}
    };
    template<typename T>T call(int,const char*,Args a){++calls;return 200+a.id;}
    template<typename T>T call(int,const char*,Args,bool* ok){*ok=true;++reads;return 4;}
    bool call_optional(int,const char*,int& result){result=63+3*64;return true;}
}
struct Game {
    int getElapsedGameTurns(){return 5;}
    int getNumTechInfos(){return 0;}
    int autoplay=0;
    bool debug=false;
    bool isDebugMode()const{return debug;}
    int getAIAutoPlay(int i)const{return i==5?autoplay:0;}
    int getActivePlayer(){return 5;}
    Game& getGame(){return *this;}
    bool isOption(int id){return id==GAMEOPTION_TECH_DIFFUSION && diffusion;}
    int getDefineINT(const char*){return 1;}
    float getDefineFLOAT(const char* key){return strstr(key,"TRADE") ? 1.5f : 3.5f;}
    int getTECH_DIFFUSION_KNOWN_TEAM_MODIFIER(){return 5;}
    int getTECH_DIFFUSION_WELFARE_THRESHOLD(){return 95;}
    int getTECH_DIFFUSION_WELFARE_MODIFIER(){return 50;}
    int getInfoTypeForString(const char*,bool){return 3;}
    bool isNetworkMultiPlayer(){return false;}
} GC;
struct Team {
    int id;
    void changeResearchProgress(int,int value,int){progress=value;}
    bool isAlive(){return id<alive;}
    bool isHasMet(int){return true;}
    bool isHasTech(int){return id==1 && known;}
    bool isOpenBorders(int){return true;}
    bool isVassal(int){return false;}
    bool isAtWar(int){return false;}
    int getBestKnownTechScorePercent(){return percent;}
    int getNumMembers(){return 1;}
    int getResearchLeft(int){return 1000;}
    int getWinForLosingResearchModifier(){return 0;}
} teams[51];
int getModifiedIntValue(int n,int p){return n*(100+p)/100;}
struct CvPlayer {
    int id, m_aiPathLengthCache[2], m_aiCostPathLengthCache[2];
    bool isNPC(){return false;}
    void chooseTech(){}
    void AI_chooseResearch(){}
    void changeOverflowResearch(int){}
    void clearResearchQueue(){}
    int getTeam()const{return teamGame && id==2 ? 0 : id;}
    int getID()const{return id;}
    bool isAlive()const{return id<alive;}
    bool isAliveAndTeam(int t)const{return isAlive()&&getTeam()==t;}
    bool isHumanPlayer(bool=false)const{return id==5 || id==6;}
    bool canTradeNetworkWith(int)const{++trades;return connected;}
    int getCommerceRate(int)const{return 88;}
    bool isCommerceFlexible(int)const{return flexible;}
    int calculateBaseNetGold()const{return -12;}
    int getCurrentResearch()const{return 1;}
    int getOverflowResearch()const{return 15;}
    int getNationalTechResearchModifier(int)const{return 1;}
    const char*getCivilizationDescription()const{return "";}
    int calculateScore(bool=false,bool=false)const;
    int calculateResearchRate(int=-1)const;
    int calculateBaseNetResearch(int)const;
    int calculateResearchModifier(int)const;
    int calculateTechDiffusionModifier(int)const;
    int getResearchTurnsLeftTimes100(int,bool)const;
    int getResearchTurnsLeft(int,bool)const;
    int rateWithModifier(int,int)const;
    int baseResearchWithModifier(int,int)const;
    void doResearch();
} players[51];
struct CvCity {
    bool capital=false, wonder=false;
    int owner=1;
    int getOwner()const{return owner;}
    bool isCapital()const{return capital;}
    bool isGovernmentCenter()const{return capital;}
    bool hasBuilding(int)const{return wonder;}
    bool isActiveBuilding(int)const{return wonder;}
    int getCommerceRateTimes100(int)const{return 3500;}
};
struct CvUnit {
    int xp=25;
    bool promoted=false;
    bool canFight()const{return true;}
    int getDamage()const{return 0;}
    int getLevel()const{return 5;}
    int getExperience()const{return xp;}
    bool isHasPromotion(int)const{return promoted;}
};
namespace TurnRules {
    enum { SCORE=4 };
    int flags=0;
    int score(const CvPlayer& player){++scoresRead;return player.isAlive()?200+player.id:0;}
}
namespace Diagnostics { void event(const char*,int,int,int,int){} }
namespace Diagnostics { void count(int,bool){} bool detailed(){return false;} }
#include "SmartPython.inl"
#include "cache.inc"
#include "research.inc"
using CvWString=std::wstring;
using LPCSTR=const char*;
using InterfaceMessageTypes=int;
using ColorTypes=int;
enum {NO_PLAYER=-1,MESSAGE_TYPE_INFO=1,MESSAGE_TYPE_DISPLAY_ONLY=2};
int fallback=0, sent=0;
struct DLL {
    DLL* getInterfaceIFace(){return this;}
    void addMessage(int,bool,int,const CvWString& text,const char*,int,const char*,int,int,int,bool,bool){
        assert(text==L"<font=2>message");
        ++sent;
    }
} dll;
DLL* gDLL=&dll;
#include "messages.inc"
void message(int recipient, bool force=false){
    AddDLLMessage(recipient,force,3,L"message",nullptr,MESSAGE_TYPE_INFO,nullptr,0,0,0,false,false);
}

int main(){
    for(int i=0;i<51;i++)players[i].id=teams[i].id=i;
    SmartPython::beginRound(true, 1);
    for(int count:{8,24,42})for(int scenario=0;scenario<16;++scenario){
        alive=count;
        diffusion=scenario%4!=1;
        known=scenario%4!=2;
        percent=scenario%4==3?95:90;
        flexible=scenario&4;
        teamGame=scenario&8;
        SmartPython::dirtyScores();
        SmartPython::dirtyTrade();
        TurnRules::flags=0;
        calls=0;
        players[0].doResearch();
        assert(calls==(scenario%4==0?alive*2:0));
        int old=progress;
        int a=players[0].getResearchTurnsLeftTimes100(1,false);
        int b=players[0].getResearchTurnsLeftTimes100(1,true);
        TurnRules::flags=TurnRules::SCORE;
        calls=scoresRead=0;
        players[0].doResearch();
        assert(old==progress);
        assert(a==players[0].getResearchTurnsLeftTimes100(1,false));
        assert(b==players[0].getResearchTurnsLeftTimes100(1,true));
        assert(calls==0 && scoresRead==(scenario%4==0?51:0));
    }
    using namespace SmartPython;
    dirtyTrade();
    trades=0;
    for(int i=0;i<10;++i)assert(tradeLink(players[0],1,true));
    assert(trades==1);
    connected=false;
    dirtyTrade();
    assert(!tradeLink(players[0],1,true) && trades==2);
    assert(enabled && font==2 && mask==63);
    message(1);assert(!sent && !fallback);
    message(1,true);message(5);message(6);
    GC.debug=true;message(1);GC.debug=false;
    assert(sent==4);
    GC.autoplay=1;message(5);message(1);GC.autoplay=0;
    assert(fallback==1 && sent==5);
    for(int i=0;i<1000;++i)assert(option("MainInterface__CycleDelayMove",2,false)==4);
    assert(reads==1);
    clearOptions();
    option("MainInterface__CycleDelayMove",2,false);
    option("other",2,false);
    option("other",2,false);
    assert(reads==4);
    CvCity city;
    assert(!cityNeedsEvent(city));
    city.wonder=true;
    assert(cityNeedsEvent(city));
    assert(cityTest(city,"canTriggerPreachingResearcherCity")==1);
    assert(cityTest(city,"canTriggerImpeachmentCity")==0);
    assert(cityTest(city,"canTriggerMonsoonCity")==-2);
    assert(cityTest(city,"custom")==-1);
    CvUnit u;
    assert(unitTest(u,"canTriggerChampionUnit")==1);
    assert(unitTest(u,"canTriggerRubiconUnit")==1);
    assert(unitTest(u,"canTriggerCarnationUnit")==0);
    u.promoted=true;
    assert(unitTest(u,"canTriggerChampionUnit")==0);
    invalidate();
    message(5);assert(fallback==2);
    assert(!mask && unitTest(u,"canTriggerRubiconUnit")==-1);
    profile=true;
    beginRound(false,2);
    {Timer t("Event","cityDoTurn");tick+=5;}
    {Timer t("Event","cityDoTurn");}
    {Timer t(PYEventModule,"onEvent");}
    assert(samples.size()==1 && samples.begin()->second.count==2);
    assert(samples.begin()->second.longest==6 && samples.begin()->second.total==7);
    beginRound(true,3);
    assert(logs==1 && samples.empty());
    reset();
    assert(!enabled && !profiling && !mask);
    puts("PASS 48 research cases, 84 -> 0 score calls with 42 players, BUG cache, events, timers");
}
