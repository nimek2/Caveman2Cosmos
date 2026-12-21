"""Run real technology loops and bonus denial functions against their old versions."""
from NativeRegression import ROOT, compile_and_run, function
import subprocess

BASE='6f2111c4967f0c14ab2abbd0e2ac475e85c01661'
current=(ROOT/'Sources/CvPlayerAI.cpp').read_text('latin1')
previous=subprocess.check_output(['git','show',BASE+':Sources/CvPlayerAI.cpp'],cwd=ROOT).decode('latin1')
tech_new=(ROOT/'Sources/CvTeamAI.cpp').read_text('latin1')
tech_old=subprocess.check_output(['git','show',BASE+':Sources/CvTeamAI.cpp'],cwd=ROOT).decode('latin1')
bonus=[];gifts=[];wonders=[]
for text,cls in [(previous,'Before'),(current,'After')]:
 bonus.append(function(text,'DenialTypes CvPlayerAI::AI_bonusTrade(').replace('CvPlayerAI::',cls+'::'))
 body=function(text,'void CvPlayerAI::AI_doDiplo(');end=body.index('"AI Vassal Tech gift"');start=body.rfind('for (int iJ',0,end)
 gifts.append('int '+cls+'::gift(int iI){TradeData item;int iBestValue=0;TechTypes eBestGiveTech=NO_TECH;'+function(body[start:],'for (int iJ')+'return eBestGiveTech;}')
for text,cls in [(tech_old,'Before'),(tech_new,'After')]:
 body=function(text,'DenialTypes CvTeamAI::AI_techTrade(')
 assert 'getSorenRandNum' not in body
 start=body.index('for (int iI = 0; iI < GC.getNumBuildingInfos(); iI++)')
 wonders.append('int '+cls+'::wonders(int eTech){'+function(body[start:],'for (int iI')+'return NO_DENIAL;}')
trade=function((ROOT/'Sources/CvPlayer.cpp').read_text('latin1'),'bool CvPlayer::canTradeItem(')
assert 'if (bTestDenial && bResult)' in trade and 'getTradeDenial(eWhoTo, item)' in trade
denial=function((ROOT/'Sources/CvPlayer.cpp').read_text('latin1'),'DenialTypes CvPlayer::getTradeDenial(')
assert 'AI_techTrade(((TechTypes)(item.m_iData))' in denial
source=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define FAssertMsg(c,msg) assert(c)
typedef int PlayerTypes;typedef int BonusTypes;typedef int TechTypes;typedef int UnitTypes;typedef int BuildingTypes;typedef int DenialTypes;typedef int AttitudeTypes;
enum{NO_DENIAL,DENIAL_JOKING,DENIAL_NO_GAIN,DENIAL_WORST_ENEMY,DENIAL_MYSTERY,DENIAL_ATTITUDE,NO_UNIT=-1,NO_TECH=-1,TRADE_TECHNOLOGIES=3,GAMEOPTION_AI_RUTHLESS=7};
enum{N=256,R=32,P=8,T=96};
namespace algo {template<class C,class V>bool any_of_equal(const C&c,V v){return std::find(c.begin(),c.end(),v)!=c.end();}}
unsigned seed=91;int rnd(int n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
long upgradeChecks=0,trainChecks=0,constructChecks=0,requirementChecks=0,denialChecks=0;
struct CvUnitInfo{int bonus;std::vector<int>others;int getPrereqAndBonus()const{return bonus;}const std::vector<int>&getPrereqOrBonuses()const{return others;}};
typedef CvUnitInfo CvBuildingInfo;
struct BonusInfo{int health,happy;int getHealth()const{return health;}int getHappiness()const{return happy;}};
struct Leader {int s,h,b;int getStrategicBonusRefuseAttitudeThreshold()const{return s;}int getHappinessBonusRefuseAttitudeThreshold()const{return h;}int getHealthBonusRefuseAttitudeThreshold()const{return b;}};
struct TradeData{int type,data;};int activeTech=-1;
void setTradeItem(TradeData*p,int type,int data){p->type=type;p->data=data;activeTech=data;}
struct Game {
 bool ruthless,train[N],construct[N];unsigned rng;std::vector<int>draws;
 bool isOption(int)const{return ruthless;}bool canEverTrain(int i)const{++trainChecks;return train[i];}bool canEverConstruct(int i)const{++constructChecks;return construct[i];}
 int getSorenRandNum(int n,const char*){draws.push_back(activeTech);rng=rng*1664525U+1013904223U;return(rng>>8)%n;}
}game;
struct Team {
 bool vassal[P],war[P],obsolete[N],warPlan,allow[T];int making[N],enemy;
 bool isVassal(int p)const{return vassal[p];}int AI_getWorstEnemy()const{return enemy;}bool hasWarPlan(bool)const{return warPlan;}
 bool isObsoleteBuilding(int i)const{return obsolete[i];}int getBuildingMaking(int i)const{return making[i];}
 int AI_techTrade(int t,int)const{++denialChecks;return allow[t]?NO_DENIAL:DENIAL_MYSTERY;}
}teams[P];
#define GET_TEAM(i) teams[i]
bool atWar(int a,int b){return teams[a].war[b];}
struct CvCity{bool upgraded[N];int allUpgradesAvailable(int i)const{++upgradeChecks;return upgraded[i]?1:NO_UNIT;}}capital;
struct State {
 int id;bool human,noCapital;int available[R],corp[R],attitude[P];bool eligible[T];
 int getID()const{return id;}int getTeam()const{return id;}bool isHumanPlayer()const{return human;}
 int getNumAvailableBonuses(int b)const{return available[b];}int AI_corporationBonusVal(int b)const{return corp[b];}
 const CvCity*getCapitalCity()const{return noCapital?0:&capital;}int getPersonalityType()const{return 0;}int AI_getAttitude(int p)const{return attitude[p];}
 int getBuildingMaking(int b)const{return teams[id].getBuildingMaking(b);}
 bool canTradeItem(int partner,TradeData item,bool denial)const{return eligible[item.data]&&(!denial||teams[id].AI_techTrade(item.data,partner)==NO_DENIAL);}
}players[P];
#define GET_PLAYER(i) players[i]
struct Globals {
 CvUnitInfo units[N];CvBuildingInfo buildings[N];BonusInfo bonuses[R];Leader leader;
 bool wonder[N],required[T][N];Game&getGame(){return game;}int getNumUnitInfos()const{return N;}int getNumBuildingInfos()const{return N;}int getNumTechInfos()const{return T;}
 const CvUnitInfo&getUnitInfo(int i)const{return units[i];}const CvBuildingInfo&getBuildingInfo(int i)const{return buildings[i];}
 const BonusInfo&getBonusInfo(int i)const{return bonuses[i];}const Leader&getLeaderHeadInfo(int)const{return leader;}
}GC;
bool isWorldWonder(int b){return GC.wonder[b];}bool isTechRequiredForBuilding(int t,int b){++requirementChecks;return GC.required[t][b];}
struct Before:State{int AI_bonusTrade(int,int)const;int gift(int);int wonders(int);};
struct After:State{int AI_bonusTrade(int,int)const;int gift(int);int wonders(int);};
BODIES
int main(){long oldUp=0,newUp=0,oldTrain=0,newTrain=0,oldReq=0,newReq=0,oldDenial=0,newDenial=0;
 for(int test=0;test<12000;++test){
  game.ruthless=rnd(2);GC.leader.s=rnd(7)-2;GC.leader.h=rnd(7)-2;GC.leader.b=rnd(7)-2;
  for(int p=0;p<P;++p){players[p].id=p;players[p].human=rnd(5)==0;players[p].noCapital=rnd(9)==0;
   teams[p].enemy=rnd(P+1)-1;teams[p].warPlan=rnd(2);
   for(int q=0;q<P;++q){players[p].attitude[q]=rnd(8)-3;teams[p].vassal[q]=rnd(20)==0;teams[p].war[q]=rnd(8)==0;}
   for(int b=0;b<R;++b){players[p].available[b]=rnd(5)==0?rnd(3):0;players[p].corp[b]=rnd(13)==0?1:0;}
   for(int t=0;t<T;++t){players[p].eligible[t]=rnd(5)==0;teams[p].allow[t]=rnd(3)!=0;}
   for(int b=0;b<N;++b){teams[p].making[b]=rnd(40)==0;teams[p].obsolete[b]=rnd(3)==0;}
  }
  for(int b=0;b<R;++b){GC.bonuses[b].health=rnd(4)-1;GC.bonuses[b].happy=rnd(4)-1;}
  for(int i=0;i<N;++i){GC.units[i].bonus=rnd(R+1)-1;GC.buildings[i].bonus=rnd(R+1)-1;
   GC.units[i].others.clear();GC.buildings[i].others.clear();if(rnd(3)==0)GC.units[i].others.push_back(rnd(R));if(rnd(3)==0)GC.buildings[i].others.push_back(rnd(R));
   capital.upgraded[i]=rnd(3)==0;game.train[i]=rnd(3)!=0;game.construct[i]=rnd(3)!=0;GC.wonder[i]=rnd(25)==0;
   for(int t=0;t<T;++t)GC.required[t][i]=rnd(20)==0;
  }
  int owner=rnd(P),partner=(owner+1+rnd(P-1))%P,bonus=rnd(R);Before a;After b;static_cast<State&>(a)=players[owner];static_cast<State&>(b)=players[owner];
  upgradeChecks=trainChecks=0;int expected=a.AI_bonusTrade(bonus,partner);oldUp+=upgradeChecks;oldTrain+=trainChecks;
  upgradeChecks=trainChecks=0;assert(b.AI_bonusTrade(bonus,partner)==expected);newUp+=upgradeChecks;newTrain+=trainChecks;
  unsigned rng=rnd(1000000);game.rng=rng;game.draws.clear();denialChecks=0;int tech=a.gift(partner);unsigned next=game.rng;std::vector<int>draws=game.draws;oldDenial+=denialChecks;
  game.rng=rng;game.draws.clear();denialChecks=0;assert(b.gift(partner)==tech);assert(game.rng==next&&game.draws==draws);newDenial+=denialChecks;
  int query=rnd(T);requirementChecks=0;expected=a.wonders(query);oldReq+=requirementChecks;
  requirementChecks=0;assert(b.wonders(query)==expected);newReq+=requirementChecks;
 }
 assert(newUp<oldUp/5&&newTrain<oldTrain/5&&newReq<oldReq/10&&newDenial<oldDenial/2);
 printf("PASS diplomacy eligibility: 12000 real bonus-denial/tech-gift/wonder comparisons; identical chosen techs and RNG draws. Upgrade checks %ld -> %ld; train %ld -> %ld; tech prerequisites %ld -> %ld; gift denials %ld -> %ld\n",oldUp,newUp,oldTrain,newTrain,oldReq,newReq,oldDenial,newDenial);
}
'''
source=source.replace('BODIES','\n'.join(bonus+gifts+wonders))
if __name__=='__main__':compile_and_run(source,'diplomacy_eligibility')
