"""Run extracted DLL code against identical synthetic states on both revisions."""
import argparse
import os
from pathlib import Path
import shlex
import subprocess as sp
import tempfile

here = Path(__file__).resolve().parent
src = here.parents[1] / 'Sources'
parser = argparse.ArgumentParser()
parser.add_argument('--before', help='e.g. 976d16e')
args = parser.parse_args()


def part(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def method(text, start):
    return part(text, start, '\n}') + '\n}\n'


def run(folder, rev):
    def read(name):
        if rev:
            return sp.check_output(['git', 'show', rev + ':Sources/' + name], cwd=src).decode('latin1')
        return (src/name).read_text('latin1')

    def compile_run(code):
        exe = folder/'test'
        (folder/'test.cpp').write_text(code)
        sp.run([os.getenv('CXX', 'g++'), '-std=c++14', '-O2', '-Wall', '-Wextra',
                '-Wno-parentheses', '-Wno-unused-function', '-Wno-unused-variable', *shlex.split(os.getenv('CXXFLAGS', '')),
                '-I', src, '-I', here, folder/'test.cpp', '-o', exe], check=True)
        return sp.check_output([exe], text=True)

    # The SDK's legacy vector iterators are raw pointers in MSVC.
    broker = read('CvContractBroker.cpp')
    header = read('CvContractBroker.h').replace('#include "CvUnitSelectionCriteria.h"', '')
    (folder/'broker.h').write_text(header.replace('private:', 'public:'))
    code = part(broker, 'CvContractBroker::CvContractBroker()', 'void CvContractBroker::log(')
    code += method(broker, 'void CvContractBroker::reset(')
    code += broker[broker.index('bool CvContractBroker::makeContract('):]
    code = code.replace('advertisingUnit* aUnit = &m_advertisingUnits[iI];', '')
    code = code.replace('erase(aUnit)', 'erase(m_advertisingUnits.begin()+iI)')
    code = code.replace('advertisingUnit& unitInfo =', '++visits; advertisingUnit& unitInfo =')
    code = code.replace('const advertisingUnit& entry =', '++builds; const advertisingUnit& entry =')
    (folder/'broker.inc').write_text(code)
    define = '#define CURRENT\n' if 'm_postNext' in broker else ''
    output = compile_run(define + (here/'broker.cpp').read_text())

    unit = read('CvUnit.cpp')
    progress = read('UnitProgress.inl')
    grants = ''
    if 'classGrants' in progress:
        grants = part(progress, 'static std::map<int, IDs> classGrants', 'static IDs passive;')
    (folder/'grants.inc').write_text(grants)
    methods = method(unit, 'void CvUnit::checkPromotionObsoletion(')
    methods += method(unit, 'void CvUnit::checkFreetoCombatClass(')
    (folder/'promotions.inc').write_text(methods)
    output += compile_run((here/'promotions.cpp').read_text())

    player = read('CvPlayer.cpp')
    reset = part(player, '//	Clear training caches', '#ifdef _DEBUG').split('#endif', 1)[1]
    rules = (here.parent/'TurnRules/rules.cpp').read_text().split('#include "methods.inc"')[0]
    rules = rules.replace('bool canHaveBuilder(int)const;', 'bool canHaveBuilder(int)const; void next(){'+reset+'}')
    rules += method(player, 'bool CvPlayer::canHaveBuilder(')
    output += compile_run(rules + (here/'builders.inc').read_text())

    # Reuse the existing small group stubs. Compile the pre-resume passes
    # up to the point where the first actual wait requires a readiness walk.
    scheduler = read('SmartUnitProcessing.inl')
    ai = read('CvPlayerAI.cpp')
    cycle = part(ai, 'if (!hasBusyUnit())\n	{\n		', 'AI_releaseStalledContractWaits();')
    cycle = 'void CvPlayerAI::prepare(){'+cycle+'} }'
    waits = part(ai, 'bool CvPlayerAI::AI_releaseStalledContractWaits()', '// ...then walk')
    waits = waits.replace('const CvUnitAI*', 'const CvUnit*') + 'return true;}'
    stub = (here.parent/'SmartUnitProcessing/units.cpp').read_text().split('#include "methods.inc"')[0]
    stub = stub.replace('#include "guard.inc"', '').replace('bool isHumanPlayer(bool)', 'bool isHumanPlayer(bool=false)')
    stub = stub.replace('struct CvUnit {', 'struct CvUnit { bool AI_isAwaitingAnswer()const{++waitVisits;return waiting;}')
    stub = stub.replace('bool AI_isForceSeparate() const {', 'void AI_separate(){split=false;} bool AI_isForceSeparate() const {++splitVisits;')
    stub = stub.replace('struct CvPlayerAI : CvPlayer {', '''struct CvPlayerAI : CvPlayer {
        void prepare(); bool AI_releaseStalledContractWaits();
        void deleteGroupCycleNode(CLLNode<int>*){assert(false);}''')
    stub = stub.replace('return node==', '++cycleVisits; return node==')
    stub = stub.replace('bool hasBusyUnit() const;', 'bool hasBusyUnit() const{return false;}')
    if 'bool checkCycle(' in scheduler:
        stub = '#define CURRENT\n'+stub
    stub = 'static int cycleVisits,splitVisits,waitVisits; static bool waiting;\n'+stub
    stub += scheduler.split('	void wake(')[0]+'}\n'+cycle+'\n'+waits
    rows = (here.parent/"SmartUnitProcessing/groups.txt").read_text().splitlines()
    (folder/"groups.inc").write_text(",".join("{" + ",".join(row.split()) + "}" for row in rows))
    output += compile_run(stub+(here/'scheduler.inc').read_text())
    print(rev or 'current', output, sep='\n', end='')
    return dict(row.split() for row in output.splitlines())


with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    if args.before:
        before = run(folder, args.before)
    after = run(folder, None)
    assert after['processed'] == '10'
    if args.before:
        assert before['assignments'] == after['assignments']
        for name in ['pairs', 'paths', 'tie_paths', 'local', 'promotions', 'builder', 'cycle', 'waits']:
            assert int(after[name]) < int(before[name]), name
