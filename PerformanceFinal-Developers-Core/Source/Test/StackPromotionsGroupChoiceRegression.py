"""Actual candidate-order helper and integration contracts for local Aid merges."""
from NativeRegression import ROOT as R, compile_and_run
s=(R/'Sources/CvUnitAI.cpp').read_bytes().decode('latin1')
for name in ('AI_group','AI_groupMergeRange'):
 a=s.index('bool CvUnitAI::'+name+'(');b=s.index('{',a)+1;depth=1
 while depth:depth+=(s[b]=='{')-(s[b]=='}');b+=1
 f=s[a:b]
 assert f.count('StackPromotionMath::preferLocalGroup(')==1
 preference = 'localStackFirst' if name == 'AI_group' else 'bPreferLocal'
 assert 'if (!(' + preference + ' && local)' in f
 assert f.index('AI_allowGroup(')<f.index('if (' + preference + ' && pBestUnit')
 assert 'StackPromotions::eligible(*this)' in f
 assert 'MISSIONAI_GROUP' in f
cpp=r'''
#include <cassert>
#include <climits>
#include <cstdio>
#include "StackPromotionMath.h"
int main(){using namespace StackPromotionMath;
 unsigned checks=0;
 for(int local=0;local<2;++local)for(int best=0;best<2;++best)
  for(int v=0;v<3000;v+=13)for(int b=0;b<3000;b+=17){
   assert(preferLocalGroup(false,local!=0,best!=0,v,b)==(v<b));
   assert(preferLocalGroup(true,local!=0,best!=0,v,b)==(local!=best?local!=0:v<b));++checks;
  }
 // Reproducer: arrival and adjacent-road travel both reported one path turn.
 // A +5 donor reward used to win at the neighbour, forever ignoring the
 // legal group already at our feet. Presence now outranks that small score.
 assert(preferLocalGroup(true,true,false,2000,1904));
 assert(!preferLocalGroup(true,false,true,1904,2000));
 assert(!preferLocalGroup(false,true,false,2000,1904));
 assert(preferLocalGroup(false,false,true,1904,2000));
 // Preserve first-on-tie order and ranking among local groups. A stronger
 // remote candidate is still available when no legal local group exists.
 assert(!preferLocalGroup(true,true,true,1000,1000));
 assert(preferLocalGroup(true,true,true,900,1000));
 assert(preferLocalGroup(true,false,false,900,1000));
 assert(preferLocalGroup(true,false,false,2000,INT_MAX));
 printf("PASS %u candidate comparisons, option OFF equivalence, exact Aid bounce reproducer and local/remote ties; both production callers verified\n",checks);
}
'''
compile_and_run(cpp, 'stack_promotions_group_choice')
