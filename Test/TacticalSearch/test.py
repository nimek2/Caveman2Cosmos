"""Compile selector loops from the requested baseline and checkout with the same world."""
import argparse
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

here = Path(__file__).resolve().parent
src = here.parents[1] / 'Sources'
parser = argparse.ArgumentParser()
parser.add_argument('--before', help='compare against the original selectors, e.g. f639637')
args = parser.parse_args()


def source(name, rev):
    if rev:
        return subprocess.check_output(['git', 'show', rev + ':Sources/' + name], cwd=src).decode('latin1')
    return (src / name).read_text('latin1')


def between(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def run(tmp, rev):
    ai = source('CvUnitAI.cpp', rev)
    unit = source('CvUnit.cpp', rev)
    player = source('CvPlayerAI.cpp', rev)
    snippets = {
        'siege': between(ai[ai.index('CvCity* CvUnitAI::AI_pickTargetCity('):],
                         'bool bVerifiedPathing = false;', '\n\tif (pBestCity != NULL)'),
        'upgrade': between(unit[unit.index('// sea units must be built on the coast'):],
                           'const bool bCoastalOnly', '\n\telse\n\t{\n\t\t// Find the closest city'),
        'air': between(ai[ai.index('int CvUnitAI::AI_airOffenseBaseValue('):],
                       '// Loop over operational range', '// Consider available defense'),
        'landing': between(ai[ai.index('bool CvUnitAI::AI_assaultSeaTransport('):],
                           'CvPlot* endTurnPlot = NULL;', 'PROFILE("CvUnitAI::AI_assaultSeaTransport.PotentialPlot")'),
        'missions': between(player, 'int CvPlayerAI::AI_cityTargetUnitsByPath(', '\n}') + '\n}\n'
                    + between(player, 'int CvPlayerAI::AI_unitTargetMissionAIs(const CvUnit* pUnit, MissionAITypes* aeMissionAI, int iMissionAICount, const CvSelectionGroup* pSkipSelectionGroup, int iMaxPathTurns', '\n}') + '\n}\n',
        'methods': ''.join(between(ai, name + ' CvUnitAI::AI_' + fn + '(', '\n}') + '\n}\n'
                           for name, fn in [('void', 'safetyEval'), ('bool', 'reachHome'),
                                            ('bool', 'protect'), ('bool', 'seaAreaAttack')])
    }
    # Count actual loop bodies, independently of how the iterator is implemented.
    for name, condition in [
        ('landing', 'if (pLoopPlot->isCoastalLand()'),
        ('methods', 'if (pLoopPlot->getOwner() == getOwner())'),
        ('methods', 'if (pLoopPlot->area() == area() && pLoopPlot->isVisible'),
    ]:
        assert snippets[name].count(condition) == 1
        snippets[name] = snippets[name].replace(condition, '++visits; ' + condition)
    for name, code in snippets.items():
        (tmp / (name + '.inc')).write_text(code)
    subprocess.run([os.getenv('CXX', 'g++'), '-std=c++17', '-O2', '-Wall', '-Werror',
                    *shlex.split(os.getenv('CXXFLAGS', '')), '-I', src, '-I', tmp,
                    '-DBEFORE=' + str(int(bool(rev))), here / 'fixture.cpp', '-o', tmp / 'test'], check=True)
    out = subprocess.check_output([tmp / 'test'], text=True)
    print(rev or 'checkout', out, sep='\n')
    return {row.split()[0]: list(map(int, row.split()[1:])) for row in out.splitlines()}


with tempfile.TemporaryDirectory() as d:
    folder = Path(d)
    before = run(folder, args.before) if args.before else None
    after = run(folder, None)
    if before:
        assert len(before) == len(after) == 9
        for key, (decision, operations) in before.items():
            assert after[key][0] == decision, key
            assert after[key][1] < operations, key
        print('PASS same fixture results, fewer operations in each measured loop')
