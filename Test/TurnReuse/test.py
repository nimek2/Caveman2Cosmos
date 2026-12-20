"""Build the actual turn loops in a synthetic world on each revision."""
from pathlib import Path
import subprocess as sp, tempfile, os, shlex, argparse

here = Path(__file__).resolve().parent
src = here.parents[1] / "Sources"
args = argparse.ArgumentParser()
args.add_argument('--before')
args = args.parse_args()

def run(d, rev):
    def read(name):
        if rev:
            return sp.check_output(['git','show',rev+':Sources/'+name],cwd=src).decode('latin1')
        return (src/name).read_text('latin1')
    def piece(name,start,end='\n}'):
        s=read(name+'.cpp')
        i=s.index(start)
        return s[i:s.index(end,i)]+('}' if end=='\n}' else '')
    code=piece('CvGameObject','void CvGameObjectUnit::foreachManipulator(')
    indexed='TurnRoster::' in read('CvPlayer.cpp')
    if indexed:
        for name in ('TurnRoster.h','TurnRoster.inl','TurnQueues.inl'):
            (d/name).write_text(read(name))
        code='#define INDEXED\n#include "TurnRoster.inl"\n#include "TurnQueues.inl"\n'+code
    code=code.replace("if (!it->second.m_bHasPromotion)", "++visits; if (!it->second.m_bHasPromotion)")
    code+='\n'+piece('CvUnit','bool CvUnit::canHealOutsideFriendlyTerritory(', '// Check if a healer')+'return false;}'
    code+='\n'+piece('CvUnit','CvUnit* CvUnit::bestInterceptor(')
    code+='\n'+piece('CvUnit','int CvUnit::interceptionChance(')
    status=piece('CvUnitAI','const int iNumStatusPromotions = GC.getNumStatusPromotions();','if (kPromotion.getLinePriority() != 1)')
    code+='\nint statuses(){int total=0;'+status+'total+=eRemoveStatus; (void)iValue; } return total;}'
    code+='\n'+piece('CvPlayer','int CvPlayer::getEventTriggerWeight(', 'if (kTrigger.isProbabilityBuildingMultiply()')+'return iProbability;}'
    code+='\n'+piece('CvPlayer','int CvPlayer::countReligionSpreadUnits(')
    domains=piece('CvPlayer','void CvPlayer::doTurnUnits()', 'if (getID() == GC.getGame().getActivePlayer()')
    domains=domains.split('m_guardableResourcePlots[iI] = eNonObsoleteBonus;')[1].split('\n\t}',1)[1]
    code+='\nvoid CvPlayer::doTurnUnits(){'+domains+'}'
    (d/'loops.inc').write_text(code)
    exe=d/'bench'
    sp.run([os.getenv('CXX','g++'),'-std=c++14','-O2',*shlex.split(os.getenv('CXXFLAGS','')),'-I',d,'-I',src,here/'bench.cpp','-o',exe],check=True)
    print(rev or 'current',flush=True)
    result=sp.check_output([exe],text=True)
    support=here.parent/'SmartSupport'
    boards=(support/'fixture.cpp').read_text().split('#include "legacy.inc"')[0]
    boards=boards.replace('struct CvPlayerAI {','static int armyVisits; struct CvPlayerAI {')
    boards=boards.replace('units()const{return roster;', 'units()const{armyVisits+=roster.size();return roster;')
    cases=(support/'cases.inc').read_text().split('static void baseline()')[0]
    for name in ('SmartSupport.inl','SmartAssignments.inl'):
        (d/name).write_text(read(name))
    (d/'boards.cpp').write_text(boards+piece('CvContractBroker','int CvContractBroker::numRequestsOutstanding(')+cases+(here/'boards.inc').read_text())
    sp.run([os.getenv('CXX','g++'),'-std=c++14','-O2',*shlex.split(os.getenv('CXXFLAGS','')),'-I',d,'-I',src,d/'boards.cpp','-o',exe],check=True)
    return result+sp.check_output([exe],text=True)

with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    before=run(d,args.before) if args.before else ''
    print(before,end='')
    after=run(d,None)
    print(after,end='')
    if before:
        assert [r.rsplit(' ',1)[0] for r in before.splitlines()]==[r.rsplit(' ',1)[0] for r in after.splitlines()]
