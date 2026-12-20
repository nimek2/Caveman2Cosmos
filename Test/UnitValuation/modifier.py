"""Check the strength fix and replay promotion class modifiers in XML order."""
import os
from pathlib import Path
import shlex
import subprocess as sp
import sys
import tempfile
import xml.etree.ElementTree as ET

src = Path(__file__).resolve().parents[2] / 'Sources'


def git(*cmd):
    return sp.check_output(['git', *cmd], cwd=src.parent)


def records():
    if '--xml' not in sys.argv:
        return '738 3\n0\n1 12 20\n3 0 -5 37 10 15 -15\n'
    paths = git('ls-tree', '-r', '--name-only', 'HEAD', 'Assets/XML/Units').decode().splitlines()

    def infos(name):
        for path in paths:
            if path.endswith('CIV4' + name + 'Infos.xml'):
                root = ET.fromstring(git('show', 'HEAD:' + path))
                for node in root.iter():
                    node.tag = node.tag.split('}')[-1]
                yield from root[0]

    classes = {c.findtext('Type'): i for i,c in enumerate(infos('UnitCombat'))}
    rows = []
    for p in infos('Promotion'):
        mods = [(classes[m.findtext('UnitCombatType')], int(m.findtext('iUnitCombatMod')))
                for m in p.findall('UnitCombatMods/*') if m.findtext('UnitCombatType') in classes]
        rows.append(str(len(mods)) + ''.join(' %d %d' % pair for pair in mods))
    return '%d %d\n' % (len(classes),len(rows)) + '\n'.join(rows)+'\n'


def block(source):
    start = source.index('AI_genericUnitValueTimes100(UnitValueFlags')
    start = source.index('//\tUnit combat modifiers',start)
    return source[start:source.index('//\tFirst strikes',start)]


old = git('show', '6c3f988:Sources/CvUnitAI.cpp').decode('latin1')
new = (src / 'CvUnitAI.cpp').read_text('latin1')
index = (src / 'UnitValuation.inl').read_text()
start = index.index('const IDs& promotionClasses(')
code = r"""
#include "RuleIndex.h"
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <iostream>
#include <map>
using UnitCombatTypes = int;
using PromotionTypes = int;
namespace SmartUnits {bool enabled;}
struct { int first; } keyedInfo;
struct CvPromotionInfo {
    std::vector<int> mods;
    bool any=false;
    bool isAnyUnitCombatModifierPercent()const{return any;}
    int getUnitCombatModifierPercent(int i)const{return mods.at(i);}
};
struct World {
    int n;
    int getNumUnitCombatInfos()const{return n;}
    std::vector<CvPromotionInfo> promotions;
    const CvPromotionInfo& getPromotionInfo(int i)const{return promotions.at(i);}
} GC;
namespace UnitValuation {
using RuleIndex::IDs;
""" + index[start:index.index('\n\t}', start)+3] + """
}
int before(int iResult, const CvPromotionInfo& kPromotion) {
    bool bPromotionHasAccountedValue=false;
""" + block(old) + """
    return iResult;
}
""" + new[new.index("static int applyClassModifier("):new.index("int\tCvUnitAI::AI_genericUnitValueTimes100(")] + """
int after(int iResult, const CvPromotionInfo& kPromotion, bool& bPromotionHasAccountedValue) {
""" + block(new) + r"""
    return iResult;
}
int main(){
    GC.n=738;
    // PROMOTION_COVER (+20 vs archers), isolate its class modifier.
    CvPromotionInfo p;
    p.mods.assign(738,0);
    p.mods[0]=20;
    bool flag=false;
    assert(before(10000,p)==10000 && after(10000,p,flag)==10014 && flag);
    assert(applyClassModifier(10000,-20,738)==9986);
    assert(applyClassModifier(10000,0,738)==10000);
    assert(applyClassModifier(100000000,55,738)==100372629);
    assert(applyClassModifier(10000,20,40)==10250);
    int count;
    std::cin>>GC.n>>count;
    assert(GC.n>0 && count>0);
    GC.promotions.resize(count);
    int entries=0;
    for(int i=0;i<count;++i){
        keyedInfo.first=i;
        auto& u=GC.promotions[i];
        u.mods.assign(GC.n,0);
        int n,c,v;
        std::cin>>n;
        u.any=n>0;
        while(n--){std::cin>>c>>v;u.mods.at(c)=v;}
        const auto& row=UnitValuation::promotionClasses(i);
        RuleIndex::IDs expected;
        for(int j=0;j<GC.n;++j)if(u.mods[j])expected.push_back(j);
        assert(row==expected);
        entries+=row.size();
        for(int value:{0,100,9999,100000}){
            bool x=false,y=false;
            SmartUnits::enabled=false;
            int a=after(value,u,x);
            SmartUnits::enabled=true;
            assert(after(value,u,y)==a && x==y);
        }
    }
    printf("PASS Cover 10000 -> 10014, %d promotions, %d dense -> %d sparse entries\n",
           count,GC.n*count,entries);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'modifier'
    sp.run([os.getenv('CXX','g++'), '-std=c++14', '-O2', *shlex.split(os.getenv('CXXFLAGS','')),
            '-I',src,'-x','c++','-','-o',exe],input=code,text=True,check=True)
    sp.run([exe],input=records(),text=True,check=True)
