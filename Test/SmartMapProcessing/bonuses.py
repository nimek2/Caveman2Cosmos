"""Compare production resource consumers with uncached scans and a Git revision."""
import argparse
import os
from pathlib import Path
import shlex
import subprocess as sp
import tempfile

here = Path(__file__).resolve().parent
src = here.parents[1]/'Sources'
parser = argparse.ArgumentParser()
parser.add_argument('--before', help='revision before per-type indexing, e.g. 19ab814')
args = parser.parse_args()


def run(folder, rev):
    def read(name):
        if rev:
            return sp.check_output(['git', 'show', rev+':Sources/'+name], cwd=src).decode('latin1')
        return (src/name).read_text('latin1')

    def method(body, name):
        start = body.index(name)
        return body[start:body.index('\n}', start)+2]+'\n'

    team = read('CvTeam.cpp')
    ai = read('CvTeamAI.cpp')
    change = method(team, 'void CvTeam::setHasTech(')
    process = method(team, 'void CvTeam::processTech(')
    # Extract the actual loops, replacing unrelated engine effects with records.
    def loop(body, key):
        start = body.rindex('\n', 0, body.index(key))+1
        brace = body.index('{', start)
        level = 0
        for end in range(brace, len(body)):
            level += (body[end]=='{')-(body[end]=='}')
            if not level:
                return body[start:end+1]+'\n'
        raise AssertionError(key)

    announce = loop(change, ' announced(TurnIndexes::')
    announce = announce[:announce.index('const CvCity* pCity')]+'events.push_back(5*N+iI);\n}}}\n'
    loops = loop(change,' oldBonuses(TurnIndexes::') + loop(change,' newBonuses(TurnIndexes::')
    loops += loop(process,' candidates(TurnIndexes::') + announce
    force = method(team, 'void CvTeam::setForceRevealedBonus(')
    force = force.replace('m_aeRevealedBonuses.erase(&eRevealedBonus)',
                          'm_aeRevealedBonuses.erase(m_aeRevealedBonuses.begin()+(&eRevealedBonus-&m_aeRevealedBonuses[0]))')
    if not rev:
        (folder/'BonusQueries.h').write_text(read('BonusQueries.h'))
    for name in ['SmartMap.inl','SmartMap.h']:
        (folder/name).write_text(read(name))
    (folder/'tech.inc').write_text(loops)
    (folder/'team.inc').write_text(force+method(ai,'int CvTeamAI::AI_calculatePlotWarValue(')
                                  +method(ai,'int CvTeamAI::AI_calculateBonusWarValue('))
    exe = folder/'bonuses'
    sp.run([os.getenv('CXX','g++'),'-std=c++14','-O2','-Wall','-Wextra','-Werror',
            *shlex.split(os.getenv('CXXFLAGS','')), *(['-DBASELINE'] if rev else []),
            '-I',folder,'-I',src,here/'bonuses.cpp','-o',exe],check=True)
    results = sp.check_output([exe],text=True)
    print(rev or 'current', results.strip(), flush=True)
    return list(map(int,results.split()))


with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    if args.before:
        baseline = run(folder,args.before)
    current = run(folder,None)
    if args.before:
        assert baseline[0] == current[0]
        assert all(new < old for new,old in zip(current[1:],baseline[1:]))
    print('PASS ordered effects and AI values. Columns: digest, tech visits, forced reveal visits, war visits, AI valuations')
