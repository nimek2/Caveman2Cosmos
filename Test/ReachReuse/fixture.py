"""Build the production BFS and sector versions without the Windows SDK."""
from pathlib import Path
import subprocess as sp

src = Path(__file__).resolve().parents[2] / 'Sources'


def generate(folder, before=None):
    def read(name):
        if before:
            return sp.check_output(['git','show',before+':Sources/'+name],cwd=src).decode('latin1')
        return (src/name).read_text('latin1')

    body=read('CvReachablePlotSet.cpp')
    code=body[body.index('CvReachablePlotSet::const_iterator::const_iterator'):body.index('bool CvReachablePlotSet::canMoveBetweenWithFlags')]
    code+=body[body.index('void CvReachablePlotSet::enumerateReachablePlotsInternal'):]
    for name,text in [('reachable.h',read('CvReachablePlotSet.h')),('reachable.inc',code)]:
        # Adapt the old MSVC iterator binding to standard C++.
        (folder/name).write_text(text.replace('::const_iterator& itr)', '::const_iterator itr)'))
    if '#include "ReachReuse.inl"' in code:
        (folder/'ReachReuse.inl').write_text(read('ReachReuse.inl'))
        (folder/'UnitWork.h').write_text(read('UnitWork.h'))
        versions=read('TravelCache.inl')
    else:
        # Revisions before shared reuse lack the version API used by the driver.
        versions=(src/'TravelCache.inl').read_text('latin1')
    (folder/'versions.inc').write_text(versions.split('#ifndef USE_OLD_PATH_GENERATOR')[0]+'}\n')
    sector=read('SmartMap.inl')
    start=sector.index('void localChange(')
    (folder/'local.inc').write_text(sector[start:sector.index('\n\t}',start)+3])
