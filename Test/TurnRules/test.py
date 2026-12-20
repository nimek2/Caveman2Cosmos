"""Use the shipped CvGameUtils methods as the oracle for the native rules."""
import os, random, shlex, subprocess, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as Obj

here = Path(__file__).resolve().parent
src = here.parents[1] / "Sources"
py = here.parents[1] / "Assets/Python"

def read(p):
    return p.read_text('latin1')

def method(file, start):
    s = read(src / (file + '.cpp'))
    a = s.index(start)
    return s[a:s.index('\n}', a)+2]+'\n'

rules = read(py/'CvGameUtils.py')
code = 'class Oracle:\n'+rules[rules.index('\tdef canBuild'):rules.index('\tdef doPillageGold')]
code = code.replace('print "CyCity == None"', 'pass').replace('print "CyCity, iProcess", argsList', 'pass')
gc = Obj()
scope = dict(GC=gc, GAME=gc, ModderGameOptionTypes=Obj(MODDERGAMEOPTION_GREATER_GREAT_FARMER=0))
exec(code,scope)
oracle = scope['Oracle']()
oracle.fScoreFreeMod = .1
oracle.SCORE_POPULATION_FACTOR,oracle.SCORE_LAND_FACTOR,oracle.SCORE_TECH_FACTOR,oracle.SCORE_WONDER_FACTOR = 5000,2000,2000,1000
proc = ['PROCESS_WEALTH_MEAGER','PROCESS_WEALTH_LESSER','PROCESS_WEALTH','PROCESS_SPY_MEAGER','PROCESS_SPY','PROCESS_OTHER']
builds = ['BUILD_ROAD','BUILD_BONUS_HORSE','BUILD_BONUS_MISSING']
gc.getInfoTypeForString = lambda n: proc.index(n) if n in proc else 0 if n=='BONUS_HORSE' else -1
gc.getMap = lambda: gc
gc.plot = lambda x,y:gc
gc.getPlayer = lambda p:gc
gc.getTeam = lambda t=0:gc
gc.getBuildInfo = lambda i:Obj(getType=lambda:builds[i])
gc.getProcessInfo = lambda i:Obj(getType=lambda:proc[i],getTechPrereq=lambda:[0,1,2,0,-1,0][i])
gc.getBonusType = lambda t:0 if bits&2 else -1
gc.isWater = lambda:bits&1
gc.canHaveBonus = lambda b,f:bits&4
gc.getNumAvailableBonuses = lambda b:2 if bits&8 else 0
gc.getModderGameOption = lambda key:bits&16
gc.isHasTech = lambda i:tech&(1<<i)
data = []
for bits in range(32):
    for b in range(3):
        data.append(oracle.canBuild((0,0,b,0)))
for tech in range(8):
    for p in range(6):
        data.append(int(oracle.cannotMaintain((gc,p))))
gc.getEstimateEndTurn = lambda:500
for i,key in enumerate(('Population','Land','Tech','Wonders')):
    setattr(gc,'getInit'+key,lambda:1)
    setattr(gc,'getMax'+key,lambda i=i:maxima[i])
    setattr(gc,'get'+('Pop' if not i else key)+'Score',lambda i=i:raw[i])
rng = random.Random(93)
for turn in range(250):
    maxima = [rng.randrange(1,50000) if turn%9 else 0 for i in range(4)]
    data.extend(maxima)
    for p in range(40):
        alive = rng.randrange(5)!=0
        raw = [rng.randint(0,m) for m in maxima]
        data.extend([int(alive),rng.randrange(40)]+raw+[oracle.calculateScore((p,False,False)) if alive else 0])

# Extra handlers, listeners, explicit defaults and scheduled work must opt out.
bug = Obj(doDeferredCalls=object(),deferredCallQueue=[])
manager = Obj(bNetworkMP=False,onGenericUpdate=object(),onGameUpdate=object(),EventHandlerMap={})
manager.EventHandlerMap['gameUpdate'] = [manager.onGenericUpdate,manager.onGameUpdate,bug.doDeferredCalls]
sys.modules.update(BugUtil=bug,BugEventManager=Obj(g_eventManager=manager))
dispatcher = Obj(_callbacks={},_baseUtils=oracle)
for name in ('canBuild','cannotMaintain','calculateScore'):
    cb = Obj(baseHandler=getattr(oracle,name),handlers=[],listeners=[],default=None,log=False)
    setattr(dispatcher,name,cb)
    dispatcher._callbacks[name] = cb
entry = read(py/'EntryPoints/CvGameInterface.py')
symbols = dict(GameUtils=dispatcher)
exec(entry[entry.index('def turnRuleMask'):],symbols)
mask = symbols['turnRuleMask']
assert mask()==15
deal = Obj(onGameUpdate=object())
sys.modules["DealUtil"] = deal
manager.EventHandlerMap['gameUpdate'].append(deal.onGameUpdate)
assert mask()==7  # an older DLL has no deal-count guard
symbols["Win32"] = Obj(invalidateSmartPython=object())
assert mask()==15
dispatcher.canBuild.listeners.append(1)
dispatcher.cannotMaintain.default=False
dispatcher.calculateScore.handlers.append(1)
assert mask()==8
bug.deferredCallQueue.append(1)
assert mask()==0
bug.deferredCallQueue.clear()
manager.EventHandlerMap['gameUpdate'].append(object())
assert mask()==0
# A handler or timer registered after the round snapshot immediately opts out.
notes = []
util = read(py/'BUG/BugUtil.py')
helpers = dict(Win32=Obj(invalidateTurnRules=notes.append),time=Obj(clock=lambda:0))
exec(util[util.index('def invalidateTurnRules'):util.index('def doDeferredCalls')], helpers)
helpers['deferCall'](lambda:None)
assert notes==[8] and helpers['deferredCallQueue']
bug.invalidateTurnRules = helpers['invalidateTurnRules']
bug.debug = lambda *args:None
callbacks = read(py/'BUG/BugGameUtils.py')
hooks = dict(BugUtil=bug)
exec(callbacks[callbacks.index('class Callback:'):callbacks.index('class GameUtilsHandler')], hooks)
custom = hooks['Callback']('canBuild',oracle.canBuild)
custom.addListener(lambda *a:None)
custom.addHandler(lambda *a:None)
assert notes==[8,7,7]
print('PASS custom BUG handlers, listeners, defaults and deferred calls',flush=True)

game = method('CvGame','void CvGame::update()')
gate = game[game.index('int reportedTurn'):game.index('int iCount = 0;')]
burst = game[game.index('if (!(TurnRules::flags & TurnRules::UPDATE)'):game.index('if (getNumGameTurnActive() == 0')]
methods = ''.join([method('CvGame','void CvGame::updateScore('),method('CvPlayer','bool CvPlayer::canHaveBuilder('),
                   method('CvSelectionGroup','void CvSelectionGroup::resetPath(')])
methods += 'void CvGame::burst(){'+gate+'for(int i=0;i<17;i++){turn+=i==4;active+=i==10;if(i==7 && deals==3)--deals;'+burst+'}}\n'
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    (path/'methods.inc').write_text(methods)
    for old in (False,True):
        subprocess.run([os.getenv('CXX','g++'),'-std=c++14','-O2','-Wall','-Wextra','-Werror',
                        *(['-DUSE_OLD_PATH_GENERATOR'] if old else []),*shlex.split(os.getenv('CXXFLAGS','')),
                        '-I'+str(src),'-I'+tmp,str(here/'rules.cpp'),'-o',str(path/'rules')],check=True)
        subprocess.run([str(path/'rules')],input=' '.join(map(str,data)),text=True,check=True)
