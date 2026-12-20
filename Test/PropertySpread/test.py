"""Replay identical synthetic worlds through checked-in DLL code before and after."""
from pathlib import Path
import argparse
import os
import shlex
from statistics import median
import subprocess as sp
import tempfile

here = Path(__file__).resolve().parent
src = here.parents[1] / 'Sources'
args = argparse.ArgumentParser()
args.add_argument('--before', default='c0ea473')
args.add_argument('--repeat', type=int, default=1, help='paired runs for the baseline and all three options')
args.add_argument('--only', choices=['cities', 'properties'])
args.add_argument('--optimized-before', action='store_true',
                  help='compare to a revision with Smart Plot Processing already enabled (properties only)')
args = args.parse_args()
if args.optimized_before:
    assert args.only == 'properties'
old_mask = 7 if args.optimized_before else 0


def generate(bench, rev):
    def read(name):
        data = sp.check_output(['git', 'show', rev + ':Sources/' + name], cwd=src) if rev else (src/name).read_bytes()
        return data.decode('latin1')

    def method(file, signature):
        text = read(file + '.cpp')
        i = text.index(signature)
        return text[i:text.index('\n}', i)+2] + '\n'

    if bench == 'cities':
        code = '' if rev else '#define UPDATED\n'
        code += '#include "cities.h"\n'
        if not rev:
            code += read('CitySpread.inl')
            code += method('CvCity', 'void CvCity::collectReligionSpread(')
        for file, signature in [('CvGame', 'bool CvGame::isCompetingCorporation('),
                                ('CvGame', 'int CvGame::getAverageCorporationInfluence('),
                                ('CvPlayer', 'int CvPlayer::getCorporationInfluence('),
                                ('CvCity', 'int CvCity::getCorporationInfluence('),
                                ('CvCity', 'void CvCity::changeReligionInfluence('),
                                ('CvCity', 'void CvCity::changeNumBonuses('),
                                ('CvCity', 'void CvCity::doReligion('),
                                ('CvCity', 'void CvCity::doCorporation('),
                                ('CvGameObject', 'void CvGameObjectCity::foreachManipulator(')]:
            code += method(file, signature)
        # Compare every threshold, even for trials that do not change the city.
        for condition in ['if (GAME.getSorenRandNum(iSpreadRand, "Religion Decay") < iDecay)',
                          'if (GAME.getSorenRandNum(iSpreadRand, "Religion Spread") < iRandThreshold)',
                          'if (iRand < iRandThreshold)',
                          'if (GC.getGame().getSorenRandNum(iRand, "Corporation Decay") < iDiff)']:
            assert condition in code
            code = code.replace(condition, 'trace(' + condition.split(' < ')[-1][:-1] + '); ' + condition)
        return code
    code = '' if rev and not args.optimized_before else '#define UPDATED\n'
    code += '#include "properties.h"\n'
    header = read('CvPropertySolver.h')
    code += header[header.index('class CvGameObject;'):header.index('#endif')]
    code += method('CvPropertyPropagator', 'void CvPropertyPropagator::getTargetObjects(')
    for name in ('getPredict', 'getCorrect'):
        code += method('CvPropertyPropagator', 'void CvPropertyPropagatorDiffuse::' + name + '(')
    solver = read('CvPropertySolver.cpp')
    code += solver[solver.index('PropertySourceContext::PropertySourceContext'):]
    return code.replace('context.doPredict(this);', '++contexts; context.doPredict(this);')


with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    for bench in ([args.only] if args.only else ['properties', 'cities']):
        for rev in [args.before, None]:
            (d/'production.inc').write_text(generate(bench, rev))
            exe = d / (bench + ('-before' if rev else ''))
            sp.run([os.getenv('CXX','g++'), '-std=c++14', '-O2', *shlex.split(os.getenv('CXXFLAGS','')),
                    '-I', d, '-I', src, '-I', here, here/(bench+'.cpp'), '-o', exe], check=True)

        def run(path, mask):
            process = sp.run([path, str(mask)], stdout=sp.PIPE, stderr=sp.PIPE)
            counters = process.stderr.decode()
            print(counters, end='', flush=True)
            process.check_returncode()
            return process.stdout, float(counters.split('ms=')[-1])

        before = d / (bench + '-before')
        print(bench, args.before)
        baseline, elapsed = run(before, old_mask)
        old, new = [elapsed], []
        for mask in range(8):
            print(bench, 'options', [4+i for i in range(3) if mask & 1 << i])
            result, elapsed = run(exe, mask)
            assert result == baseline, (bench, mask, len(result), len(baseline))
            if mask == 7:
                new.append(elapsed)
        for i in range(1, args.repeat):
            for path, mask, times in [(before, old_mask, old), (exe, 7, new)][::(-1 if i % 2 else 1)]:
                result, elapsed = run(path, mask)
                assert result == baseline
                times.append(elapsed)
        print('PASS', bench, len(baseline), 'identical trace bytes per configuration',
              'median ms', median(old), '->', median(new))
