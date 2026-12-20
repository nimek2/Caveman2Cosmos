"""Reproduce the 738-class generic strength bug using the DLL's arithmetic."""
import os
from pathlib import Path
import shlex
import subprocess as sp
import tempfile

src = Path(__file__).resolve().parents[2] / 'Sources'
old = sp.check_output(['git', 'show', '6c3f988:Sources/CvUnitAI.cpp'], cwd=src).decode('latin1')
new = (src / 'CvUnitAI.cpp').read_text('latin1')


def block(source):
    start = source.index('AI_genericUnitValueTimes100(UnitValueFlags')
    start = source.index('//\tUnit combat modifiers',start)
    return source[start:source.index('//\tFirst strikes',start)]


code = r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
using UnitCombatTypes = int;
struct World { int n; int getNumUnitCombatInfos() const {return n;} } GC;
struct Promotion {
    int mod;
    int getUnitCombatModifierPercent(int i) const {return i==0 ? mod : 0;}
};
int before(int iResult, Promotion kPromotion) {
    bool bPromotionHasAccountedValue=false;
""" + block(old) + """
    return iResult;
}
""" + new[new.index("static int applyClassModifier("):new.index("int\tCvUnitAI::AI_genericUnitValueTimes100(")] + """
int after(int iResult, Promotion kPromotion) {
    bool bPromotionHasAccountedValue=false;
""" + block(new) + r"""
    assert(bPromotionHasAccountedValue==(kPromotion.mod>0));
    return iResult;
}
int main(){
    GC.n=738;
    // PROMOTION_COVER (+20 vs archers), isolate its class modifier.
    assert(before(10000,{20})==10000);
    assert(after(10000,{20})==10014);
    assert(after(10000,{-20})==9986);
    assert(after(10000,{0})==10000);
    assert(after(100000000,{55})==100372629);
    GC.n=40;
    assert(after(10000,{20})==10250);
    GC.n=0;
    assert(after(10000,{0})==10000);
    puts("PASS Cover with 738 classes: 10000 -> 10014, penalties, zero and wide product");
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'modifier'
    sp.run([os.getenv('CXX','g++'), '-std=c++14', '-O2', *shlex.split(os.getenv('CXXFLAGS','')),
            '-x','c++','-','-o',exe],input=code,text=True,check=True)
    sp.run([exe],check=True)
