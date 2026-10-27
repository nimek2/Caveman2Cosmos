"""Execute the actual production/merge score adjustments at ON/OFF."""
from NativeRegression import ROOT, function, compile_and_run
import subprocess
import sys
import re

baseline = sys.argv[1]
city = (ROOT/'Sources/CvCityAI.cpp').read_text(encoding='latin1')
unit = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
old_city = subprocess.check_output(['git','show',baseline+':Sources/CvCityAI.cpp'],cwd=ROOT).decode('latin1')
old_unit = subprocess.check_output(['git','show',baseline+':Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
cpp = r'''
#include <cassert>
#include <cstdio>
#include <climits>
bool option=false,eligible=false;int preference=0,calls=0;
struct Group{};
namespace StackPromotions{
 bool enabled(){return option;}
 template<class T>int productionPreference(const T&,int){++calls;return option?preference:0;}
 template<class T>int mergePreference(const T&,const Group&,bool){++calls;return option&&eligible?preference:0;}
}
struct Score{
'''
for label, c, u in (('before', old_city, old_unit), ('after', city, unit)):
    f = function(c,'UnitTypes CvCityAI::AI_bestUnitAI(')
    if label == 'before':
        adjust = next(line for line in f.splitlines() if 'StackPromotions::productionPreference' in line)
    else:
        adjust = function(f[f.index('int iValue = player.AI_unitValue'):], 'if (StackPromotions::enabled())')
    cpp += 'int %s_produce(int iValue){int eUnitX=0;%s\nreturn iValue;}\n' % (label,adjust)
    for index, name in enumerate(('AI_group','AI_groupMergeRange')):
        f = function(u,'bool CvUnitAI::'+name+'(')
        assert 'const bool localStackFirst = StackPromotions::eligible(*this);' in f
        if label == 'before':
            adjust = next(line for line in f.splitlines() if 'StackPromotions::mergePreference' in line)
        else:
            match = re.search(r'if \(localStackFirst\)\s*\{\s*const int stackPreference',f)
            assert match
            adjust = function(f[match.start():], 'if (localStackFirst)')
        cpp += '''int %s_merge%d(int iValue){bool localStackFirst=option&&eligible;
Group g;Group*group=&g;Group*pLoopGroup=&g;struct Params{bool bMergeWholeGroup;}params={true};
%s
return iValue;}
''' % (label,index,adjust)
cpp += r'''
};
int main(){Score s;unsigned checks=0;
 for(int on=0;on<2;++on)for(int e=0;e<2;++e)for(int p=-30;p<=30;++p)
 for(int v=-100000;v<2000000;v+=997){
  option=on!=0;eligible=e!=0;preference=p;
  int a=s.before_produce(v);calls=0;int b=s.after_produce(v);
  assert(a==b);if(!on)assert(calls==0);
  a=s.before_merge0(v);calls=0;b=s.after_merge0(v);assert(a==b);if(!on||!e)assert(calls==0);
  a=s.before_merge1(v);calls=0;b=s.after_merge1(v);assert(a==b);if(!on||!e)assert(calls==0);
  ++checks;
 }
 // Neutral preferences must be a true identity, including values whose
 // needless intermediate multiplication by 100 would overflow a signed int.
 for(int on=0;on<2;++on){option=on!=0;eligible=true;preference=0;
  assert(s.after_produce(INT_MAX)==INT_MAX);assert(s.after_produce(INT_MIN)==INT_MIN);
  assert(s.after_merge0(INT_MAX)==INT_MAX);assert(s.after_merge1(INT_MIN)==INT_MIN);
 }
 printf("PASS %u score cases at all three actual call sites; OFF/ineligible skips preference calls; neutral ON/OFF scores preserve INT_MIN/INT_MAX without multiplication.\n",checks);
}
'''
compile_and_run(cpp,'OptionalStackScoreRegression')
