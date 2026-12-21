"""Compile production fragments with small, deterministic game objects."""
from pathlib import Path
import os
import re
import subprocess
import tempfile

here = Path(__file__).resolve().parent
src = here.parents[1] / "Sources"


def read(name):
    return (src / name).read_text(encoding="latin1")


def check(name, **fragments):
    code = (here / (name + ".cpp.in")).read_text()
    for key, value in fragments.items():
        assert code.count("//" + key) == 1
        code = code.replace("//" + key, value)
    with tempfile.TemporaryDirectory() as folder:
        cpp = Path(folder) / "fixture.cpp"
        exe = Path(folder) / "fixture"
        cpp.write_text(code)
        subprocess.run([os.getenv("CXX", "g++"), "-std=c++14", "-O2", "-I", src,
                        str(cpp), "-o", str(exe)], check=True)
        subprocess.run([exe], check=True)


player = read("CvPlayer.cpp")
start = player.index("m_pabAutomatedCanBuild = new")
end = player.index("FAssertMsg(0 < GC.getNumBonusInfos()", start)
for op in ("READ", "WRITE"):
    assert 'WRAPPER_' + op + '_CLASS_ARRAY(wrapper, "CvPlayer", REMAPPED_CLASS_TYPE_IMPROVEMENTS, GC.getNumImprovementInfos(), m_paiBuildWorkerSpeedModifierSpecific);' in player
check("storage", ALLOCATE=player[start:end])
