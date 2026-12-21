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

ai = read("CvUnitAI.cpp")
guard = ai.split("bool CvUnitAI::AI_guardCity(", 1)[1].split("\n}", 1)[0]
tail = guard[guard.rindex("if ((pBestPlot != NULL) && (pBestGuardPlot != NULL))"):]
check("orders", HELPER=read("GuardOrder.h").replace("#pragma once", ""), DISPATCH=tail[:tail.rindex("}")])
start = ai.index("static int departingHappyGuards(")
check("departure", COUNT=ai[start:ai.index("\n}", start)+2], OFFSET="departingHappyGuards(&group, &city)")
ai = read("CvUnitAI.cpp")
status = ai.split("bool CvUnitAI::AI_selectStatus(", 1)[1].split("\n}", 1)[0]
check("status", COMPARE=re.search(r"const [^\n]+ iCompare = [^;]+;", status)[0],
      HEAL=status[status.rindex("iTemp *="):].split(";", 1)[0] + ";",
      HELD=re.search(r"if \(iCompare > 0 [^\n]+", status)[0],
      STACK=re.findall(r"int iRange = ([^;]+);", status)[0],
      MEMBER=re.findall(r"int iRange = ([^;]+);", status)[1])
check("budget")
defense = ai.split("void CvUnitAI::AI_cityDefenseMove()", 1)[1]
check("review", REVIEW=defense[defense.index("bool bDanger ="):defense.index("if (MISSIONAI_REGROUP ==")])

broker = read("CvContractBroker.cpp")
start = broker.index("static int citySupportRange(")
find = broker.index("advertisingUnit* CvContractBroker::findBestUnit(")
check("broker", RANGE=broker[start:broker.index("\n}", start)+2],
      FIND=broker[find:broker.index("\n}", find)+2])
