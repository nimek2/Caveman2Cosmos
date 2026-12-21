"""Run the real map handler and its shared-interval multiplier."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
text=(ROOT/'Sources/CvPlayerAI.cpp').read_text('latin1')
method=function(text,'void CvPlayerAI::AI_doDiplo(')
old=function(subprocess.check_output(['git','show','cd42c875b:Sources/CvPlayerAI.cpp'],cwd=ROOT).decode('latin1'),'void CvPlayerAI::AI_doDiplo(')
before=function(old,'if (AI_getContactTimer(((PlayerTypes)iI), CONTACT_TRADE_MAP) == 0)')
after=function(method,'if (mapReview && AI_getContactTimer(((PlayerTypes)iI), CONTACT_TRADE_MAP) == 0)')
assert before[before.index('{'):]==after[after.index('{'):]
start=method.index('const int diplomacyReviewInterval =')
end=method.index('const bool mapReview =',start)
declarations=method[start:method.index(';',end)+1]
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#include <cstddef>
#define PROFILE(name)
#define FAssertMsg(condition,message) assert(condition)
enum {MAX_TEAMS=64,CONTACT_TRADE_MAP=0,TRADE_MAPS=0};typedef int PlayerTypes;typedef int DiploCommentTypes;
struct TradeData {int type;};void setTradeItem(TradeData*p,int kind){p->type=kind;}
template<class T>struct CLinkList {std::vector<T> data;void clear(){data.clear();}void insertAtEnd(const T&v){data.push_back(v);}};
struct CvDiploParameters {int owner;bool ai;CvDiploParameters(int who):owner(who),ai(false){}
 void setDiploComment(int){}void setAIContact(bool b){ai=b;}
 void setOurOfferList(const CLinkList<TradeData>&v){assert(v.data.size()==1&&v.data[0].type==TRADE_MAPS);}
 void setTheirOfferList(const CLinkList<TradeData>&v){assert(v.data.size()==1&&v.data[0].type==TRADE_MAPS);}};
int draws=0,eligibility=0,values=0,deals=0,offers=0;
struct Team {bool war;int price;int getAtWarCount(bool)const{return war?1:0;}int AI_mapTradeVal(int)const{++values;return price;}}teams[64];
#define GET_TEAM(i) teams[i]
struct Game {int turn;int getGameTurn()const{return turn;}int getSorenRandNum(int n,const char*){assert(n==1);++draws;return 0;}
 void implementDeal(int,int,const CLinkList<TradeData>*a,const CLinkList<TradeData>*b){assert(a->data.size()==1&&b->data.size()==1);++deals;}};
struct Leader {int getContactRand(int)const{return 1;}int getContactDelay(int)const{return 7;}};
struct Globals {Game game;Leader leader;Game&getGame(){return game;}Leader&getLeaderHeadInfo(int){return leader;}int getInfoTypeForString(const char*){return 0;}}GC;
struct Player {int id,timer;bool human,allowed;int getID()const{return id;}int getTeam()const{return id;}int getPersonalityType()const{return 0;}
 bool isHumanPlayer()const{return human;}bool canTradeItem(int,const TradeData&,bool)const{++eligibility;return allowed;}
 int AI_getContactTimer(int,int)const{return timer;}void AI_changeContactTimer(int,int,int d){timer+=d;}
 void AI_beginDiplomacy(CvDiploParameters*p,int){assert(p->ai&&p->owner==id);++offers;delete p;}
 void check(int);
}players[64];
#define GET_PLAYER(i) players[i]
void Player::check(int iI){TradeData item;CLinkList<TradeData>ourList,theirList;CvDiploParameters*pDiplo=NULL;bool abContacted[MAX_TEAMS]={};
'''+declarations+r'''
 if(routineDiplomacy){
'''+after+r'''
 }
}
void clearCounters(){draws=eligibility=values=deals=offers=0;}
int main(){int checked=0;
 for(int war=0;war<2;++war)for(int id=0;id<36;++id)for(int turn=0;turn<60;++turn){
  Player&a=players[id];Player&b=players[63];a.id=id;a.timer=0;a.human=false;a.allowed=true;b.id=63;b.human=false;b.allowed=true;
  teams[id].war=war;GC.game.turn=turn;clearCounters();a.check(63);
  const bool due=(turn+id)%6==0;
  assert(draws==int(due)&&deals==int(due)&&eligibility==2*int(due)&&values==0);++checked;
 }
 for(int human=0;human<2;++human)for(int timer=0;timer<2;++timer)for(int allowed=0;allowed<2;++allowed){
  Player&a=players[0];Player&b=players[63];a.id=0;a.timer=timer;a.allowed=true;b.id=63;b.human=human;b.allowed=allowed;
  teams[0].war=false;teams[0].price=100;teams[63].price=20;GC.game.turn=6;clearCounters();a.check(63);
  assert(draws==int(timer==0));
  assert(values==((!timer&&allowed&&human)?2:0));
  assert(offers==int(!timer&&allowed&&human)&&deals==int(!timer&&allowed&&!human));
  assert(a.timer==((!timer&&allowed&&human)?7:timer));++checked;
 }
 for(int turn=0;turn<6;++turn){int active=0;for(int id=0;id<36;++id)active+=(turn+id)%6==0;assert(active==6);}
 printf("PASS %d actual map review contracts: base 3 x multiplier 2 = six turns in peace and war, balanced phases, zero off-turn RNG/eligibility/valuation/exchange work; original offer and timer body unchanged\n",checked);
}
'''
compile_and_run(fixture,'map_review_cadence')
