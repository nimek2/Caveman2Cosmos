"""Exercise production decisions with lightweight deterministic game objects."""
from pathlib import Path
import os, subprocess, tempfile, sys
here = Path(__file__).resolve().parent
src = here.parents[1]/'Sources'
def read(name):
    return (src/name).read_text(encoding='latin1')

def method(code, signature):
    i=code.index(signature)
    return code[i:code.index('\n}',i)+2]

def compile_test(name, **parts):
    code=(here/(name+'.cpp.in')).read_text()
    for marker, text in parts.items():
        assert code.count('//'+marker)==1
        code=code.replace('//'+marker,text)
    with tempfile.TemporaryDirectory() as tmp:
        cpp=Path(tmp)/'test.cpp'
        exe=Path(tmp)/'test'
        cpp.write_text(code)
        subprocess.run([os.getenv('CXX','g++'),'-std=c++14','-O2','-I',src,cpp,'-o',exe],check=True)
        subprocess.run([exe],check=True)

unit=read('CvUnitAI.cpp')
plot=read('CvPlot.cpp')
city=read('CvCityAI.cpp')
def substring(s,start,end):
    i=s.index(start)
    return s[i:s.index(end,i)]
status=method(unit,'bool CvUnitAI::AI_selectStatus(')
evals=[substring(x,'if (combatDanger<0','if (combatDanger>0)') for x in status.split('//combat%')[1:]]
assert len(evals)==2
choose=method(city,'UnitTypes CvCityAI::AI_bestUnitAI(')
compile_test('scores',
    STACK=evals[0], MEMBER=evals[1],
    BEST=method(plot,'CvUnit* CvPlot::getBestDefender(PlayerTypes'),
    FAST=method(plot,'bool SmartUnits::bestCityDefender('),
    CHOOSE=substring(choose,'const int cacheKey = tempCriteria.getHash();','iBestValue = itr->second.iValue;'))
compile_test('air', BASE=method(read('CvUnit.cpp'),'CvUnit* CvUnit::bestInterceptor('))

def section(text,start,end):
    return text[text.index(start):text.index(end,text.index(start))+len(end)]
def mission_test(body,legacy):
    attack=method(body,'bool CvUnitAI::AI_cityAttack(')
    load=method(body,'bool CvUnitAI::AI_load(')
    ferry=method(body,'bool CvUnitAI::AI_settlerSeaFerry(')
    group=method(body,'bool CvUnitAI::AI_group(')
    compile_test('missions',
        MODE='#define LEGACY '+str(int(legacy)),
        LOAD=section(load,'CvPlot* pOldPlot' if legacy else 'const PlayerTypes owner = getOwner();',
                     'return bMoved;' if legacy else 'actor->joinGroup(other);\n\t\t\t\treturn false;'),
        ASSAULT=section(attack,'bool iAttackResult =' if legacy else 'const PlayerTypes owner = getOwner();','return iAttackResult;'),
        FERRY=section(ferry,'unloadAll();' if legacy else 'if (!atPlot(destination)','unloadAll();' if legacy else 'return landed;'),
        GROUP='const int maxPath=params.iMaxPath;' if legacy else section(group,'const UnitAITypes role =','6 : params.iMaxPath;'))

if '--compare' in sys.argv:
    mission_test(subprocess.check_output(['git','show','f5c598dde:Sources/CvUnitAI.cpp'],cwd=src).decode('latin1'),True)
mission_test(unit,False)
assert 'getBestDefender(getOwner())->getGroup()' not in unit+read('CvSelectionGroup.cpp')
assert 'pUnit->isDelayedDeath()' in method(unit,'bool CvUnitAI::AI_allowGroup(')
for kind in ('HEAL_SUPPORT','PROPERTY_CONTROL_RESPONSE'):
    assert 'MOVE_IGNORE_DANGER, false, false, MISSIONAI_'+kind not in unit
