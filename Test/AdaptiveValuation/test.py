"""Compile the production valuation methods and city-site fragments without the game."""
import os
import shlex
import subprocess
import tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
src = here.parents[1] / 'Sources'


def source(name):
    return (src / name).read_text('latin1')


def method(cls, name):
    body = source(cls + '.cpp')
    start = body.index(cls + '::' + name + ('\n' if name == 'AI_getBuildingCommerceValue' else '('))
    return body[body.rindex('\n', 0, start)+1:body.index('\n}', start)+2] + '\n'


def part(text, start, stop):
    pos = text.index(start)
    return text[pos:text.index(stop, pos)]


methods = method('CvPlayer', 'hasFreeCultureBuilding')
methods += method('CvCity', 'useAdaptiveValuation')
methods += method('CvCity', 'getBaseCommerceRateFromBuilding100')
methods += method('CvCityAI', 'getBuildingCommerceValue')
methods += method('CvCityAI', 'AI_getBuildingCommerceValue')
city = source('CvCity.h')
fields = part(city, 'struct BuildingEvaluation\n', 'int getBaseCommerceRateFromBuilding100')
assert 'BuildingEvaluation* evaluation = NULL' in city
for function in ('CalculateAllBuildingValues', 'AI_buildingValueThresholdOriginalUncached'):
    body = method('CvCityAI', function)
    assert body.count('BuildingEvaluation localEvaluation;') == 1
    assert body.count('useAdaptiveValuation() ? &localEvaluation : NULL') == 1
    assert body.count('aiPlayerCommerceRate, evaluation)') == 5
    assert 'iLimitedWonderLimit, iTotalPopulation, evaluation' in body
assert 'isAnyVicinityBonusYieldChanges()' in method('CvCityAI', 'AI_buildingYieldValue')
assert 'isAnyBonusYieldModifiers()' in method('CvCity', 'getAdditionalBaseYieldModifierByBuilding')
assert 'isAnyBonusCommerceModifiers()' in method('CvCity', 'getAdditionalCommerceRateModifierByBuilding')
assert 'isAnyBonusYieldChanges()' in method('CvCity', 'getAdditionalExtraYieldByBuilding')

site = method('CvPlayerAI', 'AI_foundValue')
assert 'EmpireAI::plan(*this) != NULL' in site
# Feed only plots which passed the engine's eligibility tests.
site_code = part(site, 'const bool sparse =', 'if (iMinRivalRange != -1)')
site_code += part(site, '// free culture building', '// easy artists')
site_code += '''
    for (int eBonus : eligible) {
'''
site_code += part(site, 'bool first;', 'iTempValue *= (bStartingLoc')
site_code += '''
        weights.push_back(iTempValue);
    }
'''
site_code += part(site, 'for (int iI = 0; iI < (int)paiBonusCount.size()', 'if (iBonusCount > 4)')
site_code += 'return Result{weights, iBonusCount, iUniqueBonusCount, bEasyCulture};\n'

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    for name, code in [('methods', methods), ('fields', fields), ('site', site_code)]:
        (folder / (name + '.inc')).write_text(code)
    exe = folder / 'valuation'
    subprocess.run([os.getenv('CXX', 'g++'), '-std=c++14', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-Wno-unused-parameter', '-Wno-parentheses', *shlex.split(os.getenv('CXXFLAGS', '')),
                    '-I'+tmp, '-I'+str(src), str(here / 'valuation.cpp'), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
