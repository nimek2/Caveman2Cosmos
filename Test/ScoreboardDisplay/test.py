"""Check the actual BUG row and redraw gate plus the native war-trade loop."""
from pathlib import Path
from types import SimpleNamespace as Obj
import os
import subprocess
import tempfile
import textwrap

root = Path(__file__).resolve().parents[2]
src = root / "Sources"
hud = (root/"Assets/Python/Screens/CvMainInterface.py").read_text("latin1")
row = hud[hud.index("\tdef scoreRelation("):hud.index("\tdef updateScoreStrings(")]
gate = hud[hud.index("\t\tbScoreDirty ="):hud.index("\t\t# Plot List Buttons", hud.index("\t\tbScoreDirty ="))]
xrange = range
TradeData = Obj
TradeableItems = Obj(TRADE_WAR=1)
DenialTypes = Obj(DENIAL_TOO_MANY_WARS=1)
exec(textwrap.dedent(row))
redraw = compile(textwrap.dedent(gate), "score redraw", "exec")
InterfaceDirtyBits = Obj(Score_DIRTY_BIT=0)
screen = None


class Team:
    def isHasMet(self, target): return target % 4 != 0
    def isAtWarWith(self, target): return target % 7 == 0
    def getName(self): return "X"


class Civ:
    def __init__(self, i): self.id = i
    def AI_isWillingToTalk(self, viewer):
        self.reads += 1
        return self.id % 5 != 0
    def AI_getAttitude(self, viewer): return self.id % 5
    def getWorstEnemyName(self): return "X" if self.id % 6 == 0 else "Y"
    def canTradeItem(self, viewer, item, test): return True
    def getTradeDenial(self, viewer, item): return int(item.iData == self.id)
    def isBusyWithWarsForDisplay(self, viewer):
        return self.id % 4 != 0 and self.id % 7 != 0


class Display:
    iMaxPcTeams = 42
    team = Team()
    def __init__(self, mode):
        self.mode, self.dirty, self.turn, self.viewer = mode, True, 1, 0
        self.scoreDiplomacy, self.frames = {}, []
        self.civs = [Civ(i) for i in range(1, 42)]
        for c in self.civs: c.reads = 0
    def isDirty(self, bit): return self.dirty
    def setDirty(self, bit, value): self.dirty = value
    def checkFlashUpdate(self): return True
    def getScoreboardMode(self, dirty): return self.mode
    def updateScoreStrings(self, screen, mode):
        self.frames.append([scoreRelation(self, mode, self.turn, self.viewer, 0, self.team,
                           c.id, c, (c.id+1)%42, self.team, True, True, True) for c in self.civs])
    def count(self): return sum(c.reads for c in self.civs)


def draw(ui):
    exec(redraw, globals(), dict(self=ui, GAME=ui, CyIF=ui, screen=None))


old, new = Display(0), Display(1)
for frame in range(120):
    old.dirty = new.dirty = frame % 10 == 0
    draw(old)
    draw(new)
assert old.frames == new.frames and (old.count(), new.count()) == (4920, 492)
assert [sum(r[k] for frame in new.frames for r in frame) for k in (1, 2, 3)] == [9720, 720, 2640]
for ui in old, new:
    mode, reads = ui.mode, ui.count()
    ui.mode = -1
    for _ in range(30): draw(ui)
    assert len(ui.frames) == 120 and ui.dirty and ui.count() == reads
    ui.mode = mode
    draw(ui)
    assert ui.count() == reads+41 and not ui.dirty
    ui.turn += 1
    draw(ui)
    ui.viewer += 1
    draw(ui)
    assert ui.count() == reads+123
print("PF6: 4920 -> 492 live rows, identical fields, 30 pending frames held, dirty retry OK")

native = (src/"CyPlayer.cpp").read_text("latin1")
start = native.index("bool CyPlayer::isBusyWithWarsForDisplay(")
native = native[start:native.index("\n}", start)+2]
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    (path/"war.inc").write_text(native)
    mode = (src/"CyGame.cpp").read_text("latin1")
    start = mode.index("int CyGame::getScoreboardMode(")
    (path/"mode.inc").write_text(mode[start:mode.index("\n}", start)+2])
    contact = (src/"CvDLLWidgetData.cpp").read_text("latin1")
    start = contact.index("case WIDGET_CONTACT_CIV:")
    (path/"contact.inc").write_text(contact[start:contact.index("case WIDGET_SCORE_BREAKDOWN:", start)])
    exe = path/"score"
    subprocess.run([os.getenv("CXX", "g++"), "-std=c++14", "-O2", "-I"+str(src),
                    "-I"+tmp, str(Path(__file__).with_name("score.cpp")), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
