"""Live welfare-score batching preserves callbacks, mutation and results."""
from pathlib import Path
import NativeRegression as nr
helper=nr.function((nr.ROOT/'Sources/CvPlayer.cpp').read_text('latin1'),'static void calculateWelfareScores(')
source=r'''
#include <cassert>
#include <vector>
#include <cstdio>
#include <climits>
typedef int PlayerTypes;enum{MAX_PLAYERS=8};
struct Player {bool alive;int id,score;bool isAlive()const{return alive;}int calculateScore(bool);};
Player players[MAX_PLAYERS];std::vector<int> calls;int behavior;
#define GET_PLAYER(i) players[i]
int Player::calculateScore(bool){calls.push_back(id);int value=score;
 if(behavior&1){int next=(id+1)%MAX_PLAYERS;players[next].alive=false;}
 if(behavior&2)for(int i=0;i<MAX_PLAYERS;++i)players[i].score+=i+1;
 return value;
}
HELPER
void legacy(int owner,int& our,int& best){
 best=0;our=players[owner].calculateScore(false);
 for(int i=0;i<MAX_PLAYERS;++i)if(players[i].isAlive()&&i!=owner){int score=players[i].calculateScore(false);if(score>best)best=score;}
}
int main(){int cases=0;
 for(int mask=0;mask<256;++mask)for(int owner=0;owner<8;++owner)for(behavior=0;behavior<4;++behavior){
  Player initial[8];for(int i=0;i<8;++i){initial[i].id=i;initial[i].alive=(mask>>i)&1;initial[i].score=(i%3==0)?-7:(i%3==1?0:100);players[i]=initial[i];}
  int our,best;calls.clear();legacy(owner,our,best);std::vector<int> expectedCalls=calls;Player final[8];for(int i=0;i<8;++i)final[i]=players[i];
  for(int i=0;i<8;++i)players[i]=initial[i];calls.clear();int actualOur,actualBest;calculateWelfareScores(owner,actualOur,actualBest);
  assert(our==actualOur&&best==actualBest&&calls==expectedCalls);
  for(int i=0;i<8;++i)assert(players[i].alive==final[i].alive&&players[i].score==final[i].score);
  ++cases;
 }
 puts("PASS 8192 actual score-batch cases: callback order, negative/tied scores, owner exclusion, live death and score mutations between callbacks; no score caching or skipped callbacks");
}
'''.replace('HELPER',helper)
nr.compile_and_run(source,'FluidLiveScoreBatch',architecture='x86')
