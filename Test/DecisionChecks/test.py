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
