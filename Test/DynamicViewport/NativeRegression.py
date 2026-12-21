"""Build extracted production methods against small engine doubles."""
from pathlib import Path
import os
import shlex
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def function(text, signature):
    start = text.index(signature)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def compile_and_run(source, name):
    with tempfile.TemporaryDirectory() as tmp:
        cpp, exe = Path(tmp)/(name + '.cpp'), Path(tmp)/name
        cpp.write_text(source)
        subprocess.run(shlex.split(os.environ.get('CXX', 'g++')) + [
            '-std=c++17', '-O2', '-I', str(ROOT/'Sources'), str(cpp), '-o', str(exe)], check=True)
        subprocess.run([exe], check=True)
