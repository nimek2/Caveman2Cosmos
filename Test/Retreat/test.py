"""Compile the actual selectors against a deterministic route and danger fixture."""
import argparse
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

here = Path(__file__).resolve().parent
src = here.parents[1] / 'Sources'
parser = argparse.ArgumentParser()
parser.add_argument('--before', help='also compare to a git revision, e.g. 20dcbe2')
args = parser.parse_args()


def run(tmp, rev=None):
    ai = (subprocess.check_output(['git', 'show', rev + ':Sources/CvUnitAI.cpp'],
          cwd=src).decode('latin1') if rev else (src / 'CvUnitAI.cpp').read_text('latin1'))
    methods = []
    for name in ('retreatToCity', 'moveIntoNearestOwnedCity', 'moveIntoCity', 'heal'):
        start = ai.index('bool CvUnitAI::AI_' + name + '(')
        methods.append(ai[start:ai.index('\n}', start) + 2])
    if rev:
        # 20dcbe2 assigns cached const route pointers to mutable locals.
        # Match their constness for GCC without changing any control flow.
        methods[0] = methods[0].replace('CvPlot* pBestPlot = NULL;', 'const CvPlot* pBestPlot = NULL;')
        methods[0] = methods[0].replace('CvPlot* endTurnPlot = NULL;', 'const CvPlot* endTurnPlot = NULL;')
    (tmp / 'methods.inc').write_text('\n'.join(methods))
    exe = tmp / 'retreat'
    subprocess.run([os.environ.get('CXX','g++'), '-std=c++14', '-O2', '-Wall', '-Wextra',
                    '-Werror', *(['-DBEFORE', '-Wno-parentheses'] if rev else []),
                    *shlex.split(os.environ.get('CXXFLAGS','')), '-I', src, '-I', tmp,
                    here / 'fixture.cpp', '-o', exe], check=True)
    subprocess.run([exe], check=True)


with tempfile.TemporaryDirectory() as folder:
    if args.before:
        run(Path(folder), args.before)
    run(Path(folder))
