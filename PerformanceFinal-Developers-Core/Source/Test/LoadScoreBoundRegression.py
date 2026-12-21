"""Check the actual bound against strict score improvement, including zero turns."""
from NativeRegression import ROOT,function,compile_and_run
helper=function((ROOT/'Sources/LoadTransportCandidate.h').read_text(),'inline int loadTransportPathLimit(')
fixture=r'''
#include <algorithm>
#include <climits>
#include <cassert>
#include <cstdio>
#define MAX_INT INT_MAX
HELPER
int main(){long comparisons=0;
 for(int c=0;c<=40;++c)for(int b=0;b<=80;++b)for(int p=0;p<=80;++p){
  int limit=loadTransportPathLimit(c,b,p);
  for(int turns=0;turns<=45;++turns){
   bool improves=turns<=c&&p+turns<b;
   bool allowed=limit>=0&&turns<=limit;
   assert(improves==allowed);++comparisons;
  }
 }
 assert(loadTransportPathLimit(MAX_INT,MAX_INT,0)==MAX_INT);
 assert(loadTransportPathLimit(MAX_INT,MAX_INT,100)==MAX_INT);
 assert(loadTransportPathLimit(MAX_INT,1,0)==0);
 assert(loadTransportPathLimit(4,0,0)==-1);
 assert(loadTransportPathLimit(7,12,20)==-1);
 printf("PASS %ld strict-score bound comparisons, configured/zero/unlimited ranges and first-tie semantics\n",comparisons);
}
'''.replace('HELPER',helper)
compile_and_run(fixture,'load_score_bound')
