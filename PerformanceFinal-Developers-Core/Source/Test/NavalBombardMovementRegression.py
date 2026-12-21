"""Both bombard branches must score movement in moves, not hundredths."""
import re
from NativeRegression import ROOT, function, compile_and_run
body=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),'bool CvUnitAI::AI_seaBombardRange(')
expressions=re.findall(r'iValue \*= 1 \+ std::min\(2, [^;]+;',body)
assert len(expressions)==2 and expressions[0]==expressions[1]
fixture=r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
struct Globals {int denominator;int getMOVE_DENOMINATOR()const{return denominator;}} GC;
struct Unit {int remaining;int getPathMovementRemaining()const{return remaining;}int score(){int iValue=1000;
'''+expressions[0]+r'''
return iValue;}};
int main(){Unit u;int cases=0;for(int d=1;d<=200;++d){GC.denominator=d;
 for(int m=0;m<=5*d;++m){u.remaining=m;int moves=(m+d-1)/d;assert(u.score()==1000*(1+std::min(2,moves)));++cases;}}
 GC.denominator=100;u.remaining=2;assert(u.score()==2000);u.remaining=100;assert(u.score()==2000);u.remaining=101;assert(u.score()==3000);
 printf("PASS %d actual bombard arrival multipliers; fractional moves match the existing second branch\n",cases);}
'''
compile_and_run(fixture,'NavalBombardMovementRegression')
