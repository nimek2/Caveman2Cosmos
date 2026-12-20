"""Compare the legacy fallbacks with the actual support board using a small fake game."""
from pathlib import Path
import os, shlex, subprocess, tempfile

here = Path(__file__).resolve().parent
src = here.parents[1] / "Sources"
ai = (src / "CvUnitAI.cpp").read_text(encoding="latin1")
broker = (src / "CvContractBroker.cpp").read_text(encoding="latin1")

def body(text, start):
    pos = text.index(start)
    return text[pos:text.index("\n}", pos)+2]

legacy = "\n".join(body(ai, "bool CvUnitAI::AI_fulfill"+name+"(")
                   for name in ("ImmediateHealerNeed", "HealerNeed"))
for name in ("airCarrier", "missileLoad"):
    legacy += "\n" + body(ai, "bool CvUnitAI::AI_"+name+"(")
legacy += "\n" + ai[ai.index("struct PropertyAmount"):ai.index("\n};", ai.index("int scorePropertyControlNeed("))]
legacy += "\n" + body(broker, "int CvContractBroker::numRequestsOutstanding(")
with tempfile.TemporaryDirectory() as folder:
    temp = Path(folder)
    (temp / "legacy.inc").write_text(legacy)
    exe = temp / "support"
    subprocess.run([os.environ.get("CXX","g++"), "-std=c++14", "-Wall", "-Wextra",
                    *shlex.split(os.environ.get("CXXFLAGS","-O2")), "-I", src, "-I", temp,
                    here / "fixture.cpp", "-o", exe],check=True)
    subprocess.run([exe],check=True)
