"""Compile the production PF helpers with deterministic OFF / ON fixtures."""
from pathlib import Path
import os
import subprocess
import tempfile

here = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    for fixture in sorted(here.glob("*.cpp")):
        exe = Path(tmp) / fixture.stem
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++14", "-O2", "-Wall", "-Wextra",
                        "-I", str(here.parents[1] / "Sources"), str(fixture), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
