"""Exercise the real Fluid pump and ValueTask on two threads without Civ4."""
from pathlib import Path
import os
import re
import csv
import subprocess as sp
import tempfile
import xml.etree.ElementTree as ET

here = Path(__file__).resolve().parent
root = here.parents[1]
src = root/'Sources'
def read(name):
    return (src/name).read_text('latin1')

def portable(name):
    # The fault containers throw on a selected allocation and otherwise
    # use the original implementation. Keep all runtime branches.
    code = read(name)
    if name == 'WorldTurnRuntime.inl':
        code = code.replace('Methods methods;', 'ProbeMethods<Methods> methods;')
        code = code.replace('std::vector<Call *> popups;', 'ProbePopups<Call*> popups;')
    return re.sub(r'^#(?:include|pragma)[^\n]*\n', '', code, flags=re.M)

plot = read('CvPlot.cpp')
for method in ['getFeatureSymbol', 'getRouteSymbol', 'getFlagSymbol', 'getRiverSymbol',
               'getNumSymbols', 'updateFeatureSymbolVisibility', 'updateRiverSymbolArt', 'hideGraphics']:
    body = plot.split('CvPlot::' + method + '(', 1)[1].split('\n}', 1)[0]
    assert body.split('{', 1)[1].lstrip().startswith('WorldPlotRefresh::beforeSymbolRead();')
game = read('CvGame.cpp')
turn = game[game.index('void CvGame::doTurn()'):]
assert turn.index('SceneRedraw::finish()') < turn.index('WorldTurn::begin(') < turn.index('TurnBatch::reconcileRoutes()')
assert game.count('void CvGame::backgroundWorldTurn(') == 1
assert 'WorldTurn::pending()' in game.split('void CvGame::updateMoves()', 1)[1].split('\n}', 1)[0]
assert read('CvPython.h').count('WorldTurn::pythonInvoke') == 12
assert 'return WorldTurn::originalDll()' in read('CvGlobals.h')
assert 'if (WorldTurn::onWorker()) WorldTurn::requestAutoSave();' in turn
assert 'BackgroundAutoSave::request(initial)' in read('WorldTurnEngineBridge.inl')
labels = ET.parse(root/'Assets/XML/GameText/FluidEndTurn_CIV4GameText.xml')
assert {t[0].text for t in labels.getroot()} == {'TXT_KEY_BUG_OPT_MAININTERFACE__FLUIDENDTURN_'+i for i in ('TEXT','HOVER')}
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    for name in ['WorldCityQueuePreview.h', 'ValueTask.h', 'WorldTurnRuntime.inl']:
        (path/name).write_text(portable(name))
    (path/'eligibility.inc').write_text('static bool canPlanWorldTurn('+
        game.split('static bool canPlanWorldTurn(',1)[1].split('\n}',1)[0]+'\n}\n')
    popup = read('WorldTurnPopupPython.inl')
    (path/'capture.inc').write_text(popup[popup.index('struct PythonPopupCall'):popup.index('static PyMethodDef popupCaptureDefinition')])
    exe = path/'fluid'
    sp.run([os.getenv('CXX','g++'), '-std=c++17','-pthread','-O2','-I'+tmp,'-I'+str(src),str(here/'runtime.cpp'),'-o',exe],check=True)
    env = {k:v for k,v in os.environ.items() if not k.startswith('C2C_')}
    env['C2C_FLUID_TIMINGS'] = str(path/'turns.tsv')
    sp.run([exe], env=env, timeout=30, check=True)
    with open(path/'turns.tsv') as f:
        rows=list(csv.DictReader(f, delimiter='\t'))
    assert len(rows)==122
    assert rows[0]['fluid']=='0' and float(rows[0]['planning_ms'])==-1
    assert rows[-1]['fluid']=='1' and float(rows[-1]['first_preview_ms'])==-1
    for row in rows[1:-1]:
        assert row['fluid']=='1' and row['phased']=='1'
        assert 0<=float(row['planning_ms'])<=float(row['first_preview_ms'])<=float(row['total_ms'])
        assert abs(sum(float(row[k]) for k in list(row)[6:])-float(row['total_ms']))<0.01
    print('PASS 120 worker rounds plus dialogs and idle input, preview, GIL handoff model, RPC, FIFO, cancellation, fallback, timing totals')
