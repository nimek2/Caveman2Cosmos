"""Native fixtures using the master SDK or C2C_CLANG23 with INCLUDE/LIB set."""
from pathlib import Path
import os
import subprocess
import re

ROOT = Path(__file__).resolve().parents[1]


def function(text, signature):
    start = text.index(signature)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def compile_and_run(source, name):
    # Keep the merged master's fixtures on the verified Clang 23 x86 runner,
    # including its modern-header varargs adapter.
    from NativeRegressionTest import compile_and_run as run_x86
    run_x86(source, name)
