"""Compile the production fragments with small deterministic game fixtures."""
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
SOURCES = HERE.parents[1] / 'Sources'


def source(name):
    return (SOURCES / (name + '.cpp')).read_text(encoding='latin1')


def between(text, start, end):
    a = text.index(start)
    return text[a:text.index(end, a)]


def check(name, **parts):
    code = (HERE / (name + '.cpp.in')).read_text()
    for key, fragment in parts.items():
        marker = '//' + key
        assert code.count(marker) == 1
        code = code.replace(marker, fragment)
    with tempfile.TemporaryDirectory() as tmp:
        cpp = Path(tmp) / 'test.cpp'
        binary = Path(tmp) / 'test'
        cpp.write_text(code)
        subprocess.run([os.getenv('CXX', 'g++'), '-std=c++14', '-O2', str(cpp),
                        '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True)


def path(name):
    text = source('CvPathGenerator').split('bool CvPathGenerator::' + name + '(', 1)[1]
    text = text.split('bool bExistingValid = false;', 1)[1]
    loop = between(text, 'for (CvPath::const_iterator itr = m_generatedPath.begin()', 'if (bExistingValid)')
    reset = between(text, 'm_generatedPath.Set(NULL);', 'CvPathGeneratorPlotInfo* plotInfo =')
    return loop[:loop.rindex('}')] + 'if (!bExistingValid) {\n' + reset + '}'


check('paths', FIRST=path('generatePath'), SECOND=path('newgeneratePath'))
check('heuristic', FUNCTION=between(source('CvGameCoreUtils'), 'int\tNewPathHeuristicFunc(', '//\tActual edge cost'))
unit = source('CvUnitAI')
check('promotions', DEFENSE=between(unit, '//\tTerrain defense', '//\tHills defense'),
      ATTACK=between(unit, '//\tTerrain attack', '//\tHills attack'))
spawns = source('CvGame').split('void CvGame::doSpawns(', 1)[1]
check('spawns', LOOP=between(spawns, 'const bool bSizeMatters =',
                             'algo::random_shuffle(validPlots, shuffleRandom);'))
