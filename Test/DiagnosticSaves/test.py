"""Exercise the production archive and diagnostic helpers without Civ4."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

here = Path(__file__).resolve().parent
root = here.parents[1]
options = ET.parse(root / 'Assets/Config/AutoSave.xml')
for key, default in [('DiagnosticSaves','True'), ('ExtendedDiagnostics','False')]:
    assert options.find(".//option[@id='%s']" % key).get('default') == default
    assert 'AutoSave__'+key in (root/'Assets/Python/BUG/Tabs/BugGeneralOptionsTab.py').read_text('latin1')
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    for cpp in sorted(here.glob('*.cpp')):
        exe = d/cpp.stem
        subprocess.run([os.getenv('CXX','g++'), '-O2', '-std=c++14', '-I'+str(root/'Sources'),
                        str(cpp), '-o', str(exe)], check=True)
        subprocess.run([str(exe)], cwd=d, check=True)
    z = d/'Diagnostic.zip'
    with zipfile.ZipFile(z) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == 8
        assert 'Turn_1.delta' in archive.namelist()
    for turn in range(8):
        target = d/('restored%d' % turn)
        subprocess.run([sys.executable,str(root/'Tools/RestoreDiagnosticSave.py'),str(z),
                        str(turn),str(target)],check=True)
        assert target.read_bytes() == (d/('%d.bin'%turn)).read_bytes()
    print('PASS last eight, rewind, failed output, CRCs and byte-exact recovery of 8 turns')
    with zipfile.ZipFile(d/'events.zip') as archive:
        events = archive.read('events.tsv').splitlines()[1:]
        assert len(events)==16383 and events[0].startswith(b'16\t') and events[-1].startswith(b'16399\t')
        assert not any(line.startswith(b'17\t') for line in events)
        print('PASS ring wrap and interrupted record')
