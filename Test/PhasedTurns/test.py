"""Run in a checkout with python3 test.py [sunlight.txt]. Requires g++."""
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile

here=Path(__file__).resolve().parent
src=here.parents[1]/"Sources"


def function(filename,signature):
    s=(src/filename).read_bytes()
    a=s.index(signature.encode())
    return s[a:s.index(b"\n}",a)+2].replace(b"\r",b"")+b"\n"


def run(folder, name, args, std):
    path=folder/(name+".exe")
    sp.run([os.getenv("CXX","g++"),"-std="+std,"-O2","-Wall","-Wextra","-Werror",
            "-I"+str(src),"-I"+str(folder),str(here/(name+".cpp")),"-o",str(path)],check=True)
    sp.run([str(path)]+args,check=True)


with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    snippets=[function('CvCity.cpp','void CvCity::'+f+'(') for f in
              ('startDeferredBonusProcessing','endDeferredBonusProcessing','changeNumBonuses')]
    snippets.append(b"namespace { TurnBatch::PlotQueue deferredPlots; bool usePlotQueue=false; }\n"
                    b"bool CvPlot::bDeferPlotGroupRecalculation=false;\n")
    snippets.extend([function('CvPlot.cpp','void CvPlot::'+f) for f in
                     ('updatePlotGroup()', 'setDeferredPlotGroupRecalculationMode(')])
    (folder/"bookkeeping.inc").write_bytes(b"".join(snippets))
    run(folder,'round',[],'c++03')
    if len(sys.argv)>1:
        run(folder,'bench',[sys.argv[1]],'c++14')
