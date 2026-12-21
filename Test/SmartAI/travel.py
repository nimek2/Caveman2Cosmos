"""Compile the DLL mission, checksum and movement code against a portable map."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

here = Path(__file__).resolve().parent
src = here.parents[1] / "Sources"


def method(name, signature):
    source = (src / (name + ".cpp")).read_text("latin1")
    start = source.index(signature)
    return source[start:source.index("\n}", start)+2] + "\n"


checksum = (src / "CheckSum.h").read_text("latin1")
methods = checksum[checksum.index("inline void CheckSum"):checksum.index("inline void CheckSum(uint32_t& iSum, bool")]
methods += method("CvPlot", "int CvPlot::routeMovementCost(")
methods += method("CvPlot", "int CvPlot::movementCost(")
methods += method("CvPathGenerator", "bool CvPathGenerator::groupMatches(")
methods += method("CvSelectionGroup", "bool CvSelectionGroup::groupPathTo(")
for setter in ("setArea", "setOwner", "setPlotType", "setTerrainType", "setFeatureType",
               "setImprovementType", "setRouteLayers", "setPlotCity", "setNOfRiver", "setWOfRiver"):
    assert "TravelCache::changed(*this)" in method("CvPlot", "void CvPlot::"+setter+"("), setter
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "travel"
    (Path(tmp) / "methods.inc").write_text(methods)
    subprocess.run([os.getenv("CXX", "g++"), "-std=c++14", "-Wall", "-Wextra", "-Werror", "-O2",
                    *shlex.split(os.getenv("CXXFLAGS", "")), "-I"+str(src), "-I"+tmp,
                    str(here/"travel.cpp"), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
