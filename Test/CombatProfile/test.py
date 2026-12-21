"""Compare the production class modifier with full scans, including dynamic combat inputs."""
from pathlib import Path
import os
import subprocess
import tempfile

here = Path(__file__).resolve().parent
src = here.parents[1]/"Sources"
unit = (src/"CvUnit.cpp").read_text("latin1")


def function(name):
    start = unit.index(name)
    return unit[start:unit.index("\n}", start)+2]


methods = ["UnitCombatKeyedInfo* CvUnit::findOrCreateUnitCombatKeyedInfo(",
           "void CvUnit::setHasUnitCombat(", "void CvUnit::changeExtraUnitCombatModifier(",
           "const UnitCombatKeyedInfo* CvUnit::findUnitCombatKeyedInfo(",
           "int CvUnit::unitCombatModifier(", "int CvUnit::getExtraUnitCombatModifier(",
           "bool CvUnit::isHasUnitCombat(",
           "const CombatProfileCache::Classes* CvUnit::combatClasses(",
           "int CvUnit::intrinsicCombatModifier(", "int CvUnit::combatModifierAgainstClasses("]
assert "m_combatProfile->invalidateModifiers()" in function("void CvUnit::changeExtraUnitCombatModifier(")
assert "m_combatProfile.reset()" in function("void CvUnit::setHasUnitCombat(")
assert "m_combatProfile.reset()" in function("void CvUnit::reset(")
assert "m_combatProfile.reset()" in function("CvUnit& CvUnit::operator=(")
read = function("void CvUnit::read(")
assert read.index("m_combatProfileSuspended = true") < read.index("m_combatProfileSuspended = false") < read.index("if (bKill)")
assert "m_combatProfile" not in function("void CvUnit::write(")
assert function("int CvUnit::maxCombatStr(").count("combatModifierAgainstClasses(") == 2
assert "combatModifierAgainstClasses(" in function("int CvUnit::airMaxCombatStr(")
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    (path/"methods.inc").write_text("\n".join(map(function, methods)))
    exe = path/"combat"
    subprocess.run([os.getenv("CXX", "g++"), "-O2", "-std=c++14", "-I"+str(src), "-I"+tmp,
                    str(here/"combat.cpp"), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
