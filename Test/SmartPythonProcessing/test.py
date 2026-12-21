"""Exercise the shipped callbacks and C++ implementations on a deterministic fixture."""
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
from types import SimpleNamespace as Obj
from xml.etree import ElementTree as ET

here = Path(__file__).resolve().parent
root = here.parents[1]
src, assets = root / "Sources", root / "Assets"
py = assets / "Python"
for mod, option, tab in (("BUG Main Interface","SmartPythonProcessing","BugGeneralOptionsTab"),
                         ("Autolog","ProfilePythonTurns","BugAutologOptionsTab")):
    xml = ET.parse(assets / "Config" / (mod+".xml"))
    assert xml.find(".//option[@id='%s']" % option).get("default") == ("True" if option == "SmartPythonProcessing" else "False")
    target = py/'BUG/PerformanceOptions.py' if option == 'SmartPythonProcessing' else (py/"BUG/Tabs"/(tab+".py"))
    assert option in target.read_text()
    texts = ET.parse(assets/"XML/GameText/SmartPythonProcessing_CIV4GameText.xml")
    assert sum(option.upper() in t.text for t in texts.iter() if t.tag.endswith("}Tag")) == 2

manager = Obj(bNetworkMP=False, EventHandlerMap={}, onCityDoTurn=object())
events = Obj(_stockTriggerTests={"check":1}, check=1)
screens = Obj(_stockSend=object())
screens.sendMessage = screens._stockSend
util = Obj(_stockSend=object(), SR=Obj(aFontList=[None]*5+["<font=2>"]))
util.sendMessage = util._stockSend
sys.modules.update(BugEventManager=Obj(g_eventManager=manager), DebugUtils=Obj(bDebugMode=False),
                   CvScreensInterface=screens, CvUtil=util, CvRandomEventInterface=events)
entry = (py/"EntryPoints/CvGameInterface.py").read_text("latin1")
exec(entry[entry.index("def smartPythonMask"):])
manager.EventHandlerMap["cityDoTurn"] = [manager.onCityDoTurn]
assert smartPythonMask() == 63+3*64
for key, bit in (("unitBuildImprovement",1),("combatLogCollateral",2),("combatLogFlanking",4),("cityDoTurn",8)):
    manager.EventHandlerMap.setdefault(key,[]).append(object())
    assert not smartPythonMask() & bit
events.check = 2
screens.sendMessage = object()
assert smartPythonMask() == 0
manager.bNetworkMP = True
assert smartPythonMask() == 0

def method(body, signature):
    i = body.index(signature)
    return body[i:body.index("\n}",i)+2]+"\n"

player = (src/"CvPlayer.cpp").read_text("latin1")
research = "".join(method(player, "int CvPlayer::"+key+"(") for key in (
    "calculateScore", "calculateResearchModifier", "calculateTechDiffusionModifier", "baseResearchWithModifier", "calculateBaseNetResearch",
    "rateWithModifier", "calculateResearchRate", "getResearchTurnsLeftTimes100", "getResearchTurnsLeft"))
research += method(player, "void CvPlayer::doResearch(")
options = (src/"CvBugOptions.cpp").read_text("latin1")
cache = method(options, "namespace SmartPython\n{")
messages = method((src/"CvGameCoreUtils.cpp").read_text("latin1"),"void AddDLLMessage(")
messages = messages[:messages.index("#ifdef _DEBUG")] + messages[messages.index("\tif ((SmartPython::mask"):messages.index("\tCy::call(")] + "++fallback;\n}\n"

def world_cases():
    import random
    rng = random.Random(913)
    rolls = []
    def draw(limit, name):
        value = rng.randrange(limit)
        rolls.extend((limit,value))
        return value

    class Plot:
        def __init__(self, f, terrain, mask, variety=0):
            self.feature, self.terrain, self.mask, self.variety = f, terrain, mask, variety
            self.imp = 2
        def getFeatureType(self): return self.feature
        def getFeatureVariety(self): return self.variety
        def getTerrainType(self): return self.terrain
        def getImprovementType(self): return self.imp
        def setImprovementType(self, x): self.imp = x
        def canHaveImprovement(self,*args): return self.mask & 1
        def canHaveFeature(self, f): return self.mask & (1 << f)
        def getX(self): return 1
        def getY(self): return 1
        def setFeatureType(self, f, v):
            self.feature, self.variety = f, v
            if f == -1: self.imp = -1

    def load(name):
        script = (py/"Contrib"/(name+".py")).read_text("latin1")
        body = script[script.index("class "+name+":"):].replace(" / "," // ")
        env = dict(GAME=Obj(getSorenRandNum=draw, getCurrentEra=lambda:0), xrange=range,
                   MAP=Obj(plot=lambda x,y:Plot(3,0,0,(3*x+y)%2)), SAMPLE_DIVISOR=800,
                   ODDS_BASE=1000, ACTIVE_ERUPT_CHANCE=60, ACTIVE_DORMANT_CHANCE=60,
                   DORMANT_ERUPT_CHANCE=20, DORMANT_EXTINCT_CHANCE=15, NEW_VOLCANO_CHANCE=1)
        exec(body,env)
        cycle = object.__new__(env[name])
        cycle.iMaxIndex = 3
        cycle._shuffle = lambda:[0,1,2]
        return cycle

    forest, volcano = load("WoodlandCycle"), load("VolcanoCycle")
    for i,key in enumerate(("TAIGA","MUDDY","LUSH")): setattr(forest,"TERRAIN_"+key,i)
    for i,key in enumerate(("FOREST_BURNT","FOREST_YOUNG","FOREST","FOREST_ANCIENT","JUNGLE","BAMBOO"),1):
        setattr(forest,"FEATURE_"+key,i)
    forest.iFactorGS = 1
    volcano.iFactorGS = 100
    volcano.FEATURE_VOLCANO_ACTIVE, volcano.FEATURE_VOLCANO_DORMANT = 7,8
    volcano.candidatePlots = [None]*3
    volcano.canFormNewVolcano = lambda p:False
    actions = []
    forest._fire = lambda p:actions.append(1)
    volcano._effect = lambda p,a:actions.append(a)
    for _ in range(30000):
        f,t,mask = rng.randrange(-1,10),rng.randrange(5),rng.randrange(128)
        tile = Plot(f,t,mask)
        rolls.clear()
        actions.clear()
        if f<7:
            forest.plots = [None,None,tile]
            forest.onBeginGameTurn([])
            assert rolls[:2] == [1,0]
            del rolls[:2]  # gate belongs to the caller of Woods.visit
        else:
            volcano.volcanoes = [tile]
            volcano.onBeginGameTurn([])
        yield " ".join(map(str,[f,t,mask,len(rolls)//2,*rolls,sum(actions),tile.feature,tile.variety,tile.imp]))

with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    (path/"research.inc").write_text(research)
    (path/"cache.inc").write_text(cache)
    (path/"messages.inc").write_text(messages)
    for name in ("rules","world"):
        exe = path/name
        subprocess.run([os.getenv("CXX","g++"),"-std=c++14","-O2","-Wall","-Wextra","-Werror",
                        *shlex.split(os.getenv("CXXFLAGS","")), "-I"+str(src),"-I"+tmp,
                        str(here/(name+".cpp")), "-o",str(exe)], check=True)
        data = "\n".join(world_cases()) if name=="world" else ""
        subprocess.run([str(exe)], input=data, text=True, check=True)
