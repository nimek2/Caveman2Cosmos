"""Adapt a single DLL switch to an isolated fixture's legacy BUG getter.
The combined test also compiles the complete PerformanceOptions module.
"""
from pathlib import Path
import re

src = Path(__file__).resolve().parents[2] / 'Sources'
module = (src/'PerformanceOptions.inl').read_text()
header = (src/'PerformanceOptions.h').read_text()
eligible = header.split('return ', 1)[1].split(';', 1)[0].replace('game.', '')
earth = module.split('const bool earth = ', 1)[1].split(';', 1)[0].replace('game.', '')


def boundary(name, key):
    start = module.index(name + 'beginRound(')
    call = module[start:module.index(';', start) + 1]
    assert call.count('"' + key + '"') == 1
    call = call.replace('game.', '').replace('earth', '(' + earth + ')')
    return re.sub(r'options\.on\(\d+, ("[^"]+")\)', '(' + eligible + r' && getBugOptionBOOL(\1, false))', call)
