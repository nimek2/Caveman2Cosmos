"""Compile production decision loops against the same fixtures on each revision."""
import argparse
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

here = Path(__file__).resolve().parent
src = here.parents[1] / 'Sources'
parser = argparse.ArgumentParser()
parser.add_argument('--before', help='compare with the unoptimized revision cc907f7')
args = parser.parse_args()


def source(cls, rev):
    name = cls + '.cpp'
    if rev:
        return subprocess.check_output(['git', 'show', rev + ':Sources/' + name], cwd=src).decode('latin1')
    return (src / name).read_text('latin1')


def method(s, signature):
    i = s.index(signature)
    return s[i:s.index('\n}', i) + 2] + '\n'


def run(folder, rev):
    unit = source('CvUnit', rev)
    ai = source('CvUnitAI', rev)
    player = source('CvPlayerAI', rev)
    methods = ''.join(method(unit, sig) for sig in (
        'void CvUnit::doCityPassiveExperience(', 'void CvUnit::testPromotionReady(',
        'bool CvUnit::canAcquirePromotionAny()', 'bool CvUnit::canUpgrade('))
    methods += method(ai, 'bool CvUnitAI::AI_upgrade()') + method(ai, 'bool CvUnitAI::AI_promote()')
    methods += method(player, 'int CvPlayerAI::AI_goldToUpgradeAllUnits(')
    (folder/'methods.inc').write_text(methods)
    a = unit.index('// Find the closest city', unit.index('// sea units must be built on the coast'))
    (folder/'nearest.inc').write_text(unit[a:unit.index('// If we can train', a)])
    convert = method(unit, 'void CvUnit::convert(')
    (folder/'transfer.inc').write_text(convert[convert.index('setFortifyTurns(0)'):convert.index('if (pUnit->getCityOfOrigin()')])
    post = method(player, 'void CvPlayerAI::AI_doTurnUnitsPost(')
    passes = post[post.index('CvPlot* pLastUpgradePlot'):post.index('// Kill off units')]
    passes = passes.replace('if (unitX->isDead()', '++visits; if (unitX->isDead()')
    (folder/'passes.inc').write_text(passes + '(void)bNoDisband; if (bValid) ++chosen; } }')
    exe = folder/'test'
    subprocess.run([os.getenv('CXX', 'g++'), '-std=c++14', '-O2', '-Wall', '-Wextra', '-Werror', '-Wno-parentheses',
                    *shlex.split(os.getenv('CXXFLAGS','')), '-I', src, '-I', folder,
                    '-DBEFORE=' + str(int(bool(rev))), here/'fixture.cpp', '-o', exe], check=True)
    output = subprocess.check_output([exe], text=True)
    print(rev or 'checkout', output, sep='\n')
    return {line.split()[0]: tuple(map(int, line.split()[1:])) for line in output.splitlines()}


with tempfile.TemporaryDirectory() as temp:
    folder = Path(temp)
    baseline = run(folder, args.before) if args.before else None
    actual = run(folder, None)
    if baseline:
        assert len(actual) == len(baseline) == 8
        for name, (result, work) in baseline.items():
            assert actual[name][0] == result and actual[name][1] < work, name
        print('PASS all eight comparisons, stable choices and invalidation checks')
