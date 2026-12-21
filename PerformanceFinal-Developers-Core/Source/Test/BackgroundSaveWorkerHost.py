"""Test-only compression gate: production receiver must release IPC while held."""
import sys,time
from pathlib import Path
runtime,session,tag,owner,gate=sys.argv[1:]
sys.path.insert(0,runtime)
import SharedSave as shared
original=shared.continuous_archive.compress
def gated(*args,**kwargs):
    while not Path(gate).exists():time.sleep(.005)
    return original(*args,**kwargs)
shared.continuous_archive.compress=gated
shared.game_worker(Path(session),tag,int(owner))
