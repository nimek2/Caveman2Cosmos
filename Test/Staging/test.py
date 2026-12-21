"""Run the DLL staging selector and army bookkeeping on a small synthetic front."""
import argparse, os, shlex, subprocess, tempfile
from pathlib import Path
here=Path(__file__).resolve().parent
src=here.parents[1]/'Sources'
parser=argparse.ArgumentParser()
parser.add_argument('--before', help='also run selector and army methods from a git revision')
parser.add_argument('--compare-pf17', action='store_true', help='also run the PF17 city threat rule on the same front')
args=parser.parse_args()
def method(file, signature, rev=None):
    s=(src/(file+'.cpp')).read_text('latin1')
    if rev:
        s=subprocess.check_output(['git','show',rev+':Sources/'+file+'.cpp'], cwd=src).decode('latin1')
    start=s.index(signature)
    return s[start:s.index('\n}',start)+2]+'\n'
def run(folder,rev=None,pf17=False):
    tmp=Path(folder)
    (tmp/'threat.inc').write_text(method('CvCityAI','int CvCityAI::AI_cityThreat(','f5c598dde' if pf17 else rev))
    (tmp/'selector.inc').write_text(method('CvUnitAI','bool CvUnitAI::AI_moveToStagingCity()',rev))
    (tmp/'army.inc').write_text(method('CvArmy','void CvArmy::addGroup(',rev)
        +method('CvArmy','void CvArmy::removeGroup(',rev)+method('CvArmy','void CvArmy::disband(',rev)
        +method('CvArmy','void CvArmy::setLeader(CvSelectionGroup*',rev))
    subprocess.run([os.getenv('CXX','g++'),'-std=c++14','-O2','-Wall','-Wextra','-Werror', *(['-DBEFORE','-Wno-conversion-null'] if rev else []),
                    *(['-DPF17_PRESSURE'] if pf17 else []), *shlex.split(os.getenv('CXXFLAGS','')), '-I',src,'-I',tmp,
                    here/'front.cpp','-o',tmp/'front'],check=True)
    subprocess.run([tmp/'front'],check=True)

with tempfile.TemporaryDirectory() as folder:
    if args.before:
        run(folder,args.before)
    if args.compare_pf17:
        run(folder,pf17=True)
    run(folder)
