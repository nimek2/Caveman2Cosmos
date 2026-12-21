"""Native score/tie differential check for exhausted hypothetical movement."""
from NativeRegression import ROOT,compile_and_run,function

path=(ROOT/'Sources/CvPathGenerator.cpp').read_text(encoding='latin1')
hypo=function(path,'bool CvPathGenerator::generatePathForHypotheticalUnit(')
assert hypo.index('pTempUnit->finishMoves();')<hypo.index('generatePath(pFrom, pTo,')
assert 'm_currentGroupMembershipChecksum = 0;' in hypo
assert 'return m_endNode ? m_endNode->m_iPathTurns : MAX_INT;' in function(path,'int CvPath::length() const')
# Both AI and alternate path implementations seed remaining movement from the
# group and increment path turns on every edge leaving an exhausted node.
assert path.count('root->m_iMovementRemaining = pGroup->movesLeft();')>=2
assert path.count('newNode->m_iPathTurns = node->m_iPathTurns + (node->m_iMovementRemaining == 0 ? 1 : 0);')>=2
source=r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#include "TenderBidBound.h"
#define PROFILE_EXTRA_FUNC()
struct CvUnit{int spent,maximum;int maxMoves()const{return maximum;}int getMoves()const{return spent;}void setMoves(int n){spent=n;}void finishMoves();int movesLeft()const;};
'''
unit=(ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
source+=function(unit,'void CvUnit::finishMoves()')+'\n'+function(unit,'int CvUnit::movesLeft() const')
source+=r'''
struct Bid{int value,length;bool local;};
unsigned state=18775;unsigned next(){state=state*1664525U+1013904223U;return state;}
int root(int n){int i=0;while((i+1)*(i+1)<=n)++i;return i;}
int select(const Bid* bids,int n,bool bound,int& score,int& calls){int winner=-1;score=0;
 for(int i=0;i<n;++i){const Bid& b=bids[i];if(!TenderBidBound::canBeat(b.value,score,b.local,bound))continue;
  ++calls;if(b.length<0)continue;int value=b.value/(1+root(b.length));if(value>score){score=value;winner=i;}}
 return winner;
}
int main(){
 CvUnit u={0,120};u.finishMoves();assert(u.movesLeft()==0);
 for(int i=0;i<10000;++i){u.maximum=next()%100000;u.spent=0;u.finishMoves();assert(u.movesLeft()==0);}
 assert(TenderBidBound::canBeat(100,50,true));
 assert(!TenderBidBound::canBeat(100,50,false)); // ties cannot replace winner
 assert(TenderBidBound::canBeat(102,50,false));
 assert(!TenderBidBound::canBeat(INT_MAX,INT_MAX/2,false));
 assert(TenderBidBound::canBeat(INT_MAX,INT_MAX/2-1,false));
 int baseline=0,optimized=0;
 for(int trial=0;trial<200000;++trial){Bid bids[32];for(int i=0;i<32;++i){Bid& b=bids[i];b.local=(next()%13)==0;b.value=int((next()>>8)%30000)-10;b.length=(next()%7)==0?-1:(b.local?0:1+int((next()>>8)%80));}
  int oldScore,newScore;int oldWinner=select(bids,32,false,oldScore,baseline),newWinner=select(bids,32,true,newScore,optimized);
  assert(oldWinner==newWinner&&oldScore==newScore);
 }
 assert(optimized<baseline);
 printf("PASS 200000 tender winners/scores/ties unchanged; hypothetical exhaustion verified; path evaluations %d -> %d\n",baseline,optimized);
}
'''
compile_and_run(source,'tender_bid_bound')
