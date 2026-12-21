"""Compile the production PF helpers with deterministic OFF / ON fixtures."""
from pathlib import Path
import os
import subprocess
import tempfile

here = Path(__file__).resolve().parent
if os.name != "nt":
    import sys
    subprocess.run([sys.executable, str(here.parent / "AttackCandidatePreflightTest.py")], check=True)
with tempfile.TemporaryDirectory() as tmp:
    path = (here.parents[1] / "Sources/CvPathGenerator.cpp").read_text(encoding="latin1")
    start = path.index("int CvPathGenerator::hypotheticalPathLength(")
    end = path.index("\n}", start) + 2
    (Path(tmp) / "TenderActual.inc").write_text(path[start:end], encoding="ascii")
    for fixture in sorted(here.glob("*.cpp")):
        exe = Path(tmp) / fixture.stem
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++14", "-O2", "-Wall", "-Wextra",
                        "-I", tmp, "-I", str(here.parents[1] / "Sources"), str(fixture), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
