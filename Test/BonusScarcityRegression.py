"""Production scarcity blocks: exact arithmetic and skipped zero-numerator work."""
from NativeRegression import ROOT,compile_and_run
import subprocess,struct

def block(text):
 marker='PROFILE("CvPlayerAI::AI_baseBonusVal::recalculate Bonus Scarcity");'
 at=text.index(marker);start=text.rfind('{',0,at);end=start+1;depth=1
 while depth:
  depth+=(text[end]=='{')-(text[end]=='}');end+=1
 return text[start:end]

# Keep the original formula as the reference after this change is committed.
reference='7eefd6bce78fa68d2c949436213ea2c7af8100a3:Sources/CvPlayerAI.cpp'
before=block(subprocess.check_output(['git','show',reference],cwd=ROOT).decode('latin1'))
after=block((ROOT/'Sources/CvPlayerAI.cpp').read_text('latin1'))
assert 'iAvailableBonusCount > 0' in after
fixture=r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <utility>
const int MAX_PLAYERS=8;typedef int PlayerTypes;const int eBonus=0;
#define PROFILE(x)
struct Player {int count,team;bool alive;mutable int calls;bool isAlive()const{return alive;}int getTeam()const{return team;}int getNumAvailableBonuses(int)const{++calls;return count;}} players[MAX_PLAYERS];
struct Team {bool met[MAX_PLAYERS];bool isHasMet(int i)const{return met[i];}} teams[MAX_PLAYERS];
#define GET_PLAYER(p) players[p]
#define GET_TEAM(t) teams[t]
struct Info {int objective;int getAIObjective()const{return objective;}};
struct Globals {Info bonus;const Info&getBonusInfo(int)const{return bonus;}} GC;
struct Value {int owner;int getTeam()const{return players[owner].team;}int getNumAvailableBonuses(int b)const{return players[owner].getNumAvailableBonuses(b);}
 std::pair<int,int> oldValue()const {int iValue=17,iTradeValue=-5;BEFORE;return std::make_pair(iValue,iTradeValue);}
 std::pair<int,int> newValue()const {int iValue=17,iTradeValue=-5;AFTER;return std::make_pair(iValue,iTradeValue);}
};
unsigned state=39;unsigned random(){state=1664525*state+1013904223;return state;}
int main(){unsigned __int64 comparisons=0,oldReads=0,newReads=0,skips=0;
 for(int trial=0;trial<20000;++trial){for(int p=0;p<MAX_PLAYERS;++p){players[p].count=random()%10000;players[p].team=random()%MAX_PLAYERS;players[p].alive=(random()%3)!=0;for(int t=0;t<MAX_PLAYERS;++t)teams[p].met[t]=(random()%3)!=0;}
 Value v;v.owner=trial%MAX_PLAYERS;players[v.owner].count=trial%2==0?0:players[v.owner].count;GC.bonus.objective=(int)(random()%101)-50;
 for(int p=0;p<MAX_PLAYERS;++p)players[p].calls=0;const std::pair<int,int> old=v.oldValue();int oldCount=0;for(int p=0;p<MAX_PLAYERS;++p){oldCount+=players[p].calls;players[p].calls=0;}
 const std::pair<int,int> now=v.newValue();int newCount=0;for(int p=0;p<MAX_PLAYERS;++p)newCount+=players[p].calls;
 assert(old==now);assert(newCount<=oldCount);if(players[v.owner].count==0){assert(newCount==1);++skips;}else assert(newCount==oldCount);
 ++comparisons;oldReads+=oldCount;newReads+=newCount;}
 unsigned __int64 result[]={comparisons,oldReads,newReads,skips};FILE* f=fopen("bonus-scarcity-results.bin","wb");fwrite(result,sizeof(result),1,f);fclose(f);
 puts("PASS production scarcity formula: zero and positive supply, alive/met filters, no known suppliers, negative/positive objective, exact value and trade arithmetic");}
'''.replace('BEFORE',before).replace('AFTER',after)
compile_and_run(fixture,'bonus_scarcity','x86')
print('Comparisons, old reads, new reads, zero-supply cases:',struct.unpack('<4Q',(ROOT/'Build/NativeAIRegression/bonus-scarcity-results.bin').read_bytes()))
