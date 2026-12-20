"""Replay the candidate term from AI_unitValue against unrelated land and air units."""
import os
from pathlib import Path
import shlex
import subprocess as sp
import tempfile

src = Path(__file__).resolve().parents[2] / 'Sources'
old = sp.check_output(['git', 'show', '3f2134b:Sources/CvPlayerAI.cpp'], cwd=src).decode('latin1')
new = (src/'CvPlayerAI.cpp').read_text('latin1')


def candidate(text, name):
    start = text.index('int iThisBombard =', text.index('int CvPlayerAI::AI_unitValue('))
    stop = text.index('if (iThisBombard == 0)', start)
    # The original loop mixed candidate strength with army totals. Keep its
    # branches and contributions to the candidate, without the army bookkeeping.
    body = text[start:stop]
    if 'iThisBombard +=' in body:
        body = body[:body.index('int iSiegeUnits')] + body[body.index('for (int iJ'):body.index('int iCollateralDamageMaxUnits =')] + '\n}}'
        body = '\n'.join(line for line in body.splitlines() if 'iTotalBombard +=' not in line and 'int iUnitCount =' not in line)
    else:
        body = body[:body.index('int iSiegeUnits')]
    return 'int ' + name + '(const Info& kUnitInfo) {\n' + body + '\nreturn iThisBombard;\n}\n'


code = r"""
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <vector>
typedef int UnitTypes;
enum { DOMAIN_LAND, DOMAIN_AIR };
struct Info {
    int bombard, chance, damage, bomb, domain;
    int getDomainType() const {return domain;}
    int getBombardRate() const {return bombard;}
    int getBreakdownChance() const {return chance;}
    int getBreakdownDamage() const {return damage;}
    int getBombRate() const {return bomb;}
};
struct Rules {
    std::vector<Info> units;
    int getNumUnitInfos() const {return units.size();}
    const Info& getUnitInfo(int u) const {return units.at(u);}
} GC;
""" + candidate(old, 'before') + candidate(new, 'after') + r"""
int main() {
    Info catapult={8,0,0,0,DOMAIN_LAND};
    GC.units.push_back(catapult);
    assert(before(catapult)==8 && after(catapult)==8);
    for (int n : {6,10,15,12,6}) GC.units.push_back({0,10,n,0,DOMAIN_LAND});
    assert(before(catapult)==57 && after(catapult)==8);
    printf("PASS catapult %d -> %d\n",before(catapult),after(catapult));
    GC.units.push_back({0,0,0,19,DOMAIN_LAND});
    GC.units.push_back({0,0,0,30,DOMAIN_AIR});
    assert(before(catapult)==76 && after(catapult)==8);
    assert(after(GC.units[2])==10 && after(GC.units[6])==19);
    assert(after({5,7,9,3,DOMAIN_LAND})==14);
    assert(after({0,0,0,0,DOMAIN_LAND})==0);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'siege'
    sp.run([os.getenv('CXX','g++'), '-std=c++14', '-O2', *shlex.split(os.getenv('CXXFLAGS','')),
            '-x','c++','-','-o',exe],input=code,text=True,check=True)
    sp.run([exe],check=True)
