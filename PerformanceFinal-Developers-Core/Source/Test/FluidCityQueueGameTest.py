# Python 2.4; private native game fixture, loaded as SunlightBench by its runner.
from CvPythonExtensions import *
import os,time,traceback

OUT=os.environ['FLUID_QUEUE_OUTPUT']
MODE=os.environ['FLUID_QUEUE_MODE']
ready=False
started=False
finished=False
stage=0
frames=0
startTurn=-1
owner=-1
actions=[]
expected={}
actionIndex=0
pendingAction=False
actionFrames=0
lastTurn=-1
previewWitness=None

def write(name,text):
 f=open(os.path.join(OUT,name),'w')
 try:f.write(text)
 finally:f.close()

def status(text):write('status.txt',text+'\n')
def onLoad(args):CyInterface().setPausedPopups(True)
def onInterfaceReady():
 global ready
 ready=True
 CyInterface().setPausedPopups(True)
 status('LOADED queue fixture')

def queue(city):
 result=[]
 for i in xrange(city.getOrderQueueLength()):
  order=city.getOrderFromQueue(i)
  result.append((int(order.eOrderType),order.iData1 & 65535,int(order.bSave)))
 return result

def snapshot(turn):
 gc=CyGlobalContext();game=gc.getGame();rows=[]
 rows.append(('RNG',game.getMapRand().getSeed(),game.getSorenRand().getSeed()))
 rows.append(('OPTIONS',tuple([int(game.isOption(i)) for i in xrange(gc.getNumGameOptionInfos())])))
 for i in xrange(gc.getMAX_PLAYERS()):
  player=gc.getPlayer(i)
  if not player.isAlive():continue
  rows.append(('P',i,player.getTeam(),player.getNumCities(),player.getNumUnits(),player.getTotalPopulation(),player.getGold(),player.getCurrentResearch()))
  city,it=player.firstCity(False)
  while city:
   rows.append(('C',i,city.getID(),city.getX(),city.getY(),city.getPopulation(),city.getFood(),city.getNumBuildings(),city.getProductionProgress(),city.getCulture(i),tuple(queue(city))))
   city,it=player.nextCity(it,False)
  unit,it=player.firstUnit(False)
  groups={}
  while unit:
   groupId=unit.getGroupID()
   rows.append(('U',i,unit.getID(),unit.getUnitType(),unit.getX(),unit.getY(),unit.getDamage(),unit.getExperience(),unit.getLevel(),unit.getMoves(),groupId,unit.getUnitAIType(),unit.getFortifyTurns(),int(unit.isMadeAttack()),int(unit.isCargo())))
   if groupId>=0 and groupId not in groups:
    group=unit.getGroup();groups[groupId]=True
    missions=tuple([(int(group.getMissionType(j)),group.getMissionData1(j)) for j in xrange(group.getLengthMissionQueue())])
    rows.append(('G',i,groupId,group.getActivityType(),group.getAutomateType(),group.getNumUnits(),missions))
   unit,it=player.nextUnit(it,False)
  making=tuple([(player.getBuildingCount(j),player.getBuildingCountPlusMaking(j)) for j in xrange(gc.getNumBuildingInfos())])
  rows.append(('MAKING',i,making))
 m=CyMap()
 for j in xrange(m.getGridWidth()*m.getGridHeight()):
  plot=m.plotByIndex(j)
  rows.append(('M',j,plot.getOwner(),plot.getPlotType(),plot.getTerrainType(),plot.getFeatureType(),plot.getBonusType(-1),plot.getImprovementType(),plot.getRouteType()))
 write('world-%d.txt'%turn,'\n'.join(map(repr,rows))+'\n')

def select(city):
 ui=CyInterface()
 assert hasattr(ui,'selectCity'),'CyInterface.selectCity is unavailable'
 ui.selectCity(city,False)
 head=ui.getHeadSelectedCity()
 assert head and head.getID()==city.getID(),'City selection failed'

def prepareActions():
 gc=CyGlobalContext();player=gc.getPlayer(owner);choices=[]
 city,it=player.firstCity(False)
 while city:
  current=queue(city)
  if current and current[0][0] in (int(OrderTypes.ORDER_TRAIN),int(OrderTypes.ORDER_CONSTRUCT)):
   existing=[item[1] for item in current if item[0]==int(OrderTypes.ORDER_CONSTRUCT)]
   builds=[]
   for i in xrange(gc.getNumBuildingInfos()):
    if i not in existing and gc.getBuildingInfo(i).getProductionCost()>0 and city.canConstruct(i,False,False,False):
     builds.append(i)
     if len(builds)==4:break
   if len(builds)==4:choices.append((city.getID(),builds))
  if len(choices)==2:break
  city,it=player.nextCity(it,False)
 assert len(choices)==2,'Need two cities with four available buildings'
 first,builds=choices[0];second,other=choices[1]
 actions.extend([('push',first,builds[0],False,True,False),('push',first,builds[1],False,True,False),('push',first,builds[2],False,False,True),('pop',first,1),('push',first,builds[3],True,True,False),('push',second,other[0],False,True,False)])
 write('actions.txt',repr(actions)+'\n')
 select(player.getCity(first))
 CyInterface().clearSelectedCities()

def perform(action,preview):
 gc=CyGlobalContext();city=gc.getPlayer(owner).getCity(action[1]);select(city)
 before=queue(city)
 if action[0]=='push':
  unused,cityId,building,alt,shift,ctrl=action
  after=before[:]
  if not (shift or ctrl) and after:del after[0]
  order=(int(OrderTypes.ORDER_CONSTRUCT),building,int(alt))
  if shift and after and after[0][0]!=int(OrderTypes.ORDER_MAINTAIN):after.append(order)
  else:after.insert(0,order)
  CyMessageControl().sendPushOrder(cityId,OrderTypes.ORDER_CONSTRUCT,building,alt,shift,ctrl)
 else:
  unused,cityId,index=action;after=before[:];del after[index]
  gc.getGame().selectedCitiesGameNetMessage(GameMessageTypes.GAMEMESSAGE_POP_ORDER,index,0,0,False,False,False,False)
 expected[city.getID()]=after
 if preview:
  assert queue(city)==after,'City Python queue did not reflect buffered input'
  ui=CyInterface()
  assert ui.getNumOrdersQueued()==len(after),'Native EXE queue length disagrees'
  for i in xrange(len(after)):
   assert (int(ui.getOrderNodeType(i)),ui.getOrderNodeData1(i),int(ui.getOrderNodeSave(i)))==after[i],'Native EXE queue row disagrees'

def simulationWitness():
 gc=CyGlobalContext();game=gc.getGame();player=gc.getPlayer(owner)
 counts=[]
 for action in actions:
  if action[0]=='push':
   city=player.getCity(action[1]);building=action[2]
   counts.append((action[1],building,player.getBuildingCount(building),player.getBuildingCountPlusMaking(building),city.getProgressOnBuilding(building),city.getPopulation(),city.getFood()))
 return (game.getMapRand().getSeed(),game.getSorenRand().getSeed(),player.getGold(),tuple(counts))

def buffered(args):
 global stage,previewWitness
 try:
  assert MODE=='fluid' and stage==1,'Unexpected preview callback'
  previewWitness=simulationWitness()
  for action in actions:perform(action,True)
  assert simulationWitness()==previewWitness,'Preview mutated production counters, stored production, city state or RNG'
  write('preview-simulation-witness.txt',repr(previewWitness)+'\n')
  # Reopen the first city and force the ordinary HUD to reconstruct its rows.
  select(CyGlobalContext().getPlayer(owner).getCity(actions[0][1]))
  import CvScreensInterface
  CvScreensInterface.mainInterface.bBuildWorkQueue=True
  stage=2
  write('preview-queues.txt',repr(expected)+'\n')
 except:
  status('ERROR '+traceback.format_exc());raise

def drawn(args):
 try:
  assert stage==2,'Preview redraw ran before the commands'
  import CvScreensInterface
  interface=CvScreensInterface.mainInterface
  first=actions[0][1]
  assert interface.InCity and interface.InCity.iCityID==first,'Wrong HUD city'
  mirror=interface.InCity.WorkQueue
  actual=[(entry[0].split('|')[1],entry[1]) for entry in mirror]
  types={int(OrderTypes.ORDER_TRAIN):'UNIT',int(OrderTypes.ORDER_CONSTRUCT):'BUILDING',int(OrderTypes.ORDER_CREATE):'PROJECT',int(OrderTypes.ORDER_MAINTAIN):'PROCESS',int(OrderTypes.ORDER_LIST):'LIST'}
  wanted=[(types[entry[0]],entry[1]) for entry in expected[first]]
  assert actual==wanted,'Rebuilt visible HUD queue differs from the preview'
  assert simulationWitness()==previewWitness,'HUD rebuild mutated the simulation before merge'
  write('preview-render-ready.txt',repr(actual)+'\n')
 except:
  status('ERROR '+traceback.format_exc());raise

def beforePublication(args):
 # The private runner emits this with the worker finished and previews hidden,
 # immediately before the unmodified FIFO executes. Production may have finished
 # an old queue head since the earlier input frame; model the same packets on
 # this completed base, rather than restoring an obsolete preview of that head.
 if stage!=2:return
 gc=CyGlobalContext();player=gc.getPlayer(owner)
 expected.clear()
 for action in actions:
  cityId=action[1]
  if cityId not in expected:expected[cityId]=queue(player.getCity(cityId))
 write('completed-world-queues.txt',repr(expected)+'\n')
 for action in actions:
  current=expected[action[1]]
  if action[0]=='pop':
   if action[2]>=0 and action[2]<len(current):del current[action[2]]
  else:
   unused,cityId,building,alt,shift,ctrl=action
   if not (shift or ctrl) and current:del current[0]
   order=(int(OrderTypes.ORDER_CONSTRUCT),building,int(alt))
   if shift and current and current[0][0]!=int(OrderTypes.ORDER_MAINTAIN):current.append(order)
   else:current.insert(0,order)
 write('publication-expected-queues.txt',repr(expected)+'\n')

def committed():
 # Recorded only after real world publication has drained the FIFO.
 path=os.path.join(OUT,'world-worker.tsv.buffer.tsv')
 if not os.path.exists(path):return False
 lines=open(path).readlines()
 return len(lines)>1 and int(lines[-1].split('\t')[0])==startTurn

def requestEndTurn():
 game=CyGlobalContext().getGame()
 # Private diagnostic binding bypasses queued load-migration dialogs and
 # idle-city prompts, while retaining the normal human player turn pipeline.
 assert hasattr(game,'forceHumanEndTurnForQueueTest'),'Missing private turn driver'
 assert game.forceHumanEndTurnForQueueTest(),'Human End Turn refused'

def finishActions():
 global stage,lastTurn,frames
 player=CyGlobalContext().getPlayer(owner)
 for cityId in expected:
  assert queue(player.getCity(cityId))==expected[cityId],'FIFO publication differs from the preview'
 turn=CyGlobalContext().getGame().getGameTurn()
 assert turn==startTurn+1,'Orders required an extra End Turn'
 write('same-turn-merge.txt',repr(expected)+'\n')
 snapshot(turn);lastTurn=turn;stage=4;frames=0
 CyInterface().clearSelectedCities()
 status('MERGED same turn; checking two subsequent world turns')

def onUpdate(args):
 global stage,frames,startTurn,owner,started,finished,actionIndex,pendingAction,actionFrames,lastTurn
 if not ready or finished:return
 try:
  gc=CyGlobalContext();game=gc.getGame()
  if not game.isFinalInitialized():return
  if stage==0:
   # Give the runner time to activate the otherwise hidden test window. Real
   # city input also requires an active, render-ready game window.
   if MODE=='fluid':
    if not os.path.exists(os.path.join(OUT,'start-test.txt')) or not Win32.isRenderWindowReady():
     status('READY activate the private game and create start-test.txt');return
   frames+=1
   if frames<30:return
   import BugOptions,BugCore
   BugCore.game.AutoSave.setContinuousSave(False)
   option=BugOptions.getOption('MainInterface__DynamicTurns')
   if option is not None:option.setValue(MODE=='fluid')
   gc.refreshOptionsBUG()
   assert game.recalculateModifiersForBenchmark(),'Full recalculation failed'
   startTurn=game.getGameTurn();owner=game.getActivePlayer();lastTurn=startTurn
   assert startTurn==3622 and game.getAIAutoPlay(owner)==0,'Wrong Sunlight manual fixture'
   prepareActions();snapshot(startTurn)
   if MODE=='fluid':
    import CvEventInterface
    events=CvEventInterface.getEventManager()
    events.addEventHandler('worldWorkerBufferedInput',buffered)
    events.addEventHandler('worldWorkerPreviewDrawn',drawn)
    events.addEventHandler('worldWorkerBeforePublication',beforePublication)
   started=True;stage=1;frames=0
   status('RUNNING first world turn '+MODE)
   requestEndTurn()
   return
  if stage==1 and MODE=='control' and game.getGameTurn()==startTurn+1:
   stage=3;frames=0
  if stage==2:
   if committed():finishActions()
   return
  if stage==3:
   if pendingAction:
    actionFrames+=1
    cityId=actions[actionIndex][1]
    if queue(gc.getPlayer(owner).getCity(cityId))!=expected[cityId]:
     assert actionFrames<120,'Control command did not execute';return
    pendingAction=False;actionIndex+=1
   if actionIndex<len(actions):
    perform(actions[actionIndex],False);pendingAction=True;actionFrames=0;return
   finishActions();return
  if stage==4:
   frames+=1
   if frames==10:requestEndTurn()
   if game.getGameTurn()>lastTurn:
    # Game update is reached after the background job has published.
    assert game.getGameTurn()==lastTurn+1,'Skipped world boundary'
    lastTurn=game.getGameTurn();snapshot(lastTurn);frames=0
    if lastTurn==startTurn+3:
     finished=True;status('COMPLETE preview, same-turn merge and two later world turns')
 except:
  finished=True;status('ERROR '+traceback.format_exc());raise
