"""Exercise production decision scopes and hot loops with a deterministic game stub."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

here=Path(__file__).resolve().parent
src=here.parents[1]/'Sources'
ai=(src/'CvUnitAI.cpp').read_text('latin1')

def extract(start,end):
    i=ai.index(start)
    return ai[i:ai.index(end,i)]

methods=extract('struct CityApproaches\n','void CvUnitAI::AI_attackCityMove(')
methods+=extract('struct ThreatCursor\n','bool CvUnitAI::exposedToDanger(')
methods+=extract('namespace {\n\tbool canPathTo(', '/********')
explore=extract('bool dirty=true;\n\twhile (!plotValues.empty())','if (pBestPlot && pBestExplorePlot)')
ai=(src/'CvSelectionGroupAI.cpp').read_text('latin1')
guard=extract('// Only compare consecutive idle retries','resetPath();')
ai=(src/'CvSelectionGroup.cpp').read_text('latin1')
island=extract('if (plot()->area()->getNumUnrevealedTiles(getTeam())', '\n\t{\n\t\tint iBestValue;')
with tempfile.TemporaryDirectory() as d:
    tmp=Path(d)
    (tmp/'guard.inc').write_text(guard)
    (tmp/'island.inc').write_text(island)
    (tmp/'methods.inc').write_text(methods)
    (tmp/'explore.inc').write_text(explore)
    subprocess.run([os.getenv('CXX','g++'),'-std=c++14','-O2','-Wall','-Wextra','-Werror',
                    *shlex.split(os.getenv('CXXFLAGS','')), '-I',src,'-I',tmp,
                    here/'spikes.cpp','-o',tmp/'spikes'],check=True)
    subprocess.run([tmp/'spikes'],check=True)
