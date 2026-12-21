# Python 2.4; isolated native-game citizen/governor regression hook.
from CvPythonExtensions import *
import os,time,traceback
OUT=os.environ['FLUID_QUEUE_OUTPUT'];MODE=os.environ['FLUID_QUEUE_MODE']
ready=False;finished=False;started=False;stage=0;frames=0;startTurn=-1;owner=-1
actions=[];expected={};actionIndex=0;pendingAction=False;actionFrames=0;lastTurn=-1
previewWitness=None;previewStates=[];choices=[];massMoves=[]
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


def select(city):
 ui=CyInterface()
 assert hasattr(ui,'selectCity'),'CyInterface.selectCity is unavailable'
 head=ui.getHeadSelectedCity()
 if head and head.getID()==city.getID() and head.getOwner()==city.getOwner():return
 ui.selectCity(city,False)
 head=ui.getHeadSelectedCity()
 assert head and head.getID()==city.getID(),'City selection failed'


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


def allocation(city):
 gc=CyGlobalContext()
 specs=tuple([(city.getSpecialistCount(i),city.getForceSpecialistCount(i),int(city.AI_isEmphasizeSpecialist(i))) for i in xrange(gc.getNumSpecialistInfos())])
 plots=[]
 for i in xrange(gc.getNUM_CITY_PLOTS()):
  plot=city.getCityIndexPlot(i)
  if not plot or plot.getX()<0:plots.append(None);continue
  worker=plot.getWorkingCity()
  who=None
  if worker and worker.getID()>=0:who=(worker.getOwner(),worker.getID())
  plots.append((int(city.isWorkingPlot(plot)),who))
 return (int(city.isCitizensAutomated()),city.getWorkingPopulation(),city.getSpecialistPopulation(),specs,tuple(plots),tuple([int(city.AI_isEmphasize(i)) for i in xrange(gc.getNumEmphasizeInfos())]))

def economy(city):
 return (city.getPopulation(),city.getFood(),city.getProductionProgress(),city.getBaseGreatPeopleRate(),city.getGreatPeopleRate(),city.getGreatPeopleProgress(),tuple([city.getYieldRate(i) for i in xrange(3)]),tuple([city.getCommerceRateTimes100(i) for i in xrange(4)]),tuple(queue(city)))

def witness():
 gc=CyGlobalContext();game=gc.getGame();rows=[]
 rows.append((game.getMapRand().getSeed(),game.getSorenRand().getSeed()))
 for i in xrange(gc.getMAX_PLAYERS()):
  player=gc.getPlayer(i)
  if not player.isAlive():continue
  rows.append((i,player.getGold(),player.getTotalPopulation(),player.getCurrentResearch()))
  city,it=player.firstCity(False)
  while city:
   rows.append((i,city.getID(),allocation(city),economy(city)))
   city,it=player.nextCity(it,False)
 return tuple(rows)

def rawWitness():
 game=CyGlobalContext().getGame();previous=game.citizenRawReadbackForTest(True)
 try:return witness()
 finally:game.citizenRawReadbackForTest(previous)

def prepareActions():
 gc=CyGlobalContext();player=gc.getPlayer(owner)
 city,it=player.firstCity(False)
 while city:
  specialists=[i for i in xrange(gc.getNumSpecialistInfos()) if gc.getSpecialistInfo(i).isVisible() and gc.getSpecialistInfo(i).getGreatPeopleRateChange()>0 and city.isSpecialistValid(i,1)]
  plots=[]
  for i in xrange(1,gc.getNUM_CITY_PLOTS()):
   plot=city.getCityIndexPlot(i)
   if plot and plot.getX()>=0 and city.canWork(plot) and city.isWorkingPlot(plot):plots.append(i)
  if specialists and plots and city.getPopulation()>=4:choices.append((city.getID(),specialists[0],plots[0]))
  if len(choices)==2:break
  city,it=player.nextCity(it,False)
 assert len(choices)==2,'Need two populated cities with eligible specialists and worked plots'
 for cityId,specialist,plot in choices:
  city=player.getCity(cityId)
  existing=[item[1] for item in queue(city) if item[0]==int(OrderTypes.ORDER_CONSTRUCT)]
  building=[i for i in xrange(gc.getNumBuildingInfos()) if i not in existing and gc.getBuildingInfo(i).getProductionCost()>0 and city.canConstruct(i,False,False,False)][0]
  actions.append((cityId,'QUEUE_BUILD',building,0,False))
  actions.extend([(cityId,'TASK_SET_AUTOMATED_CITIZENS',0,0,False),(cityId,'TASK_CHANGE_SPECIALIST',specialist,1,False),(cityId,'TASK_CHANGE_SPECIALIST',specialist,-1,False),(cityId,'TASK_CHANGE_WORKING_PLOT',plot,0,False),(cityId,'TASK_CHANGE_WORKING_PLOT',plot,0,False),(cityId,'TASK_SET_AUTOMATED_CITIZENS',0,0,True)])
  for i in xrange(gc.getNumEmphasizeInfos()):
   actions.extend([(cityId,'TASK_SET_EMPHASIZE',i,0,True),(cityId,'TASK_SET_EMPHASIZE',i,0,False)])
  actions.extend([(cityId,'TASK_EMPHASIZE_SPECIALIST',specialist,0,True),(cityId,'TASK_CHANGE_SPECIALIST',specialist,2,False),(cityId,'TASK_CHANGE_SPECIALIST',specialist,-1,False),(cityId,'TASK_EMPHASIZE_SPECIALIST',specialist,0,False)])
  # Retain a different final priority in each city to exercise the next turns.
  yieldType=0
  if cityId!=choices[0][0]:yieldType=1
  emphasis=[i for i in xrange(gc.getNumEmphasizeInfos()) if gc.getEmphasizeInfo(i).getYieldChange(yieldType)>0][0]
  assert emphasis>=0,'Missing food/production emphasis'
  actions.append((cityId,'TASK_SET_EMPHASIZE',emphasis,0,True))
 write('actions.txt',repr(actions)+'\n');write('cities.txt',repr(choices)+'\n')
 CyInterface().clearSelectedCities()

def perform(action,preview):
 gc=CyGlobalContext();cityId,name,a,b,option=action;city=gc.getPlayer(owner).getCity(cityId)
 select(city)
 before=allocation(city)
 oldQueue=queue(city)
 if name=='QUEUE_BUILD':CyMessageControl().sendPushOrder(cityId,OrderTypes.ORDER_CONSTRUCT,a,False,True,False)
 else:CyMessageControl().sendDoTask(cityId,getattr(TaskTypes,name),a,b,option,False,False,False)
 if preview:
  after=allocation(city)
  if name=='QUEUE_BUILD':assert queue(city)==oldQueue+[(int(OrderTypes.ORDER_CONSTRUCT),a,0)],'Mixed production queue preview failed'
  if name=='TASK_SET_EMPHASIZE':assert bool(city.AI_isEmphasize(a))==option,'Priority flag not visible immediately'
  if name=='TASK_EMPHASIZE_SPECIALIST':assert bool(city.AI_isEmphasizeSpecialist(a))==option,'Specialist priority not visible immediately'
  if name=='TASK_SET_AUTOMATED_CITIZENS':assert bool(city.isCitizensAutomated())==option,'Governor flag not visible immediately'
  if name=='TASK_CHANGE_SPECIALIST' and not before[0]:
   assert after[3][a][0]==before[3][a][0]+b,'Manual specialist count not visible immediately'
  if name=='TASK_SET_EMPHASIZE':
   changes=sum([abs(after[3][i][0]-before[3][i][0]) for i in xrange(len(after[3]))])
   changes+=sum([int(after[4][i][0]!=before[4][i][0]) for i in xrange(len(after[4])) if after[4][i] is not None and before[4][i] is not None])
   massMoves.append((action,changes))
  if name=='TASK_CHANGE_WORKING_PLOT' and city.canWork(city.getCityIndexPlot(a)):
   assert before[4][a][0]!=after[4][a][0],'Worked tile did not toggle'
  assert city.getWorkingPopulation()>=0 and city.getSpecialistPopulation()>=0,'Negative population'
  assert city.getWorkingPopulation()+city.getSpecialistPopulation()<=city.getPopulation()+city.totalFreeSpecialists(),'Assignments exceed population'
  previewStates.append((action,after,economy(city)))

def buffered(args):
 global stage,previewWitness
 try:
  assert stage==1 and MODE=='fluid'
  previewWitness=rawWitness()
  for action in actions:
   perform(action,True)
   observed=rawWitness()
   if observed!=previewWitness:
    write('raw-before.txt',repr(previewWitness)+'\n');write('raw-after.txt',repr(observed)+'\n');write('raw-mutation-action.txt',repr(action)+'\n')
    raise AssertionError('Citizen preview changed raw cities/player economy or RNG')
  write('preview-states.txt','\n'.join(map(repr,previewStates))+'\n')
  assert len(set([repr(s[1][3:5]) for s in previewStates]))>4,'Governor did not exercise multiple assignments'
  assert max([n for action,n in massMoves])>=4,'Priorities did not exercise a bulk reassignment'
  write('mass-reassignments.txt',repr(massMoves)+'\n')
  write('preview-simulation-witness.txt',repr(previewWitness)+'\n')
  select(CyGlobalContext().getPlayer(owner).getCity(choices[0][0]))
  stage=2
 except:status('ERROR '+traceback.format_exc());raise

def drawn(args):
 try:
  import CvScreensInterface
  interface=CvScreensInterface.mainInterface
  assert interface.InCity and interface.InCity.iCityID==choices[0][0],'HUD selection not rebuilt'
  class ScreenWitness:
   def __init__(self):self.calls=[]
   def __getattr__(self,name):
    def call(*args):self.calls.append((name,args))
    return call
  screen=ScreenWitness()
  # Run the actual HUD renderer and verify every displayed specialist count.
  interface.updateCitizenButtons(screen)
  interface.updateSelectionButtons(screen)
  city=interface.InCity.CyCity;gc=CyGlobalContext()
  labels=dict([(args[0],args[1]) for name,args in screen.calls if name=='modifyLabel'])
  for i in xrange(gc.getNumSpecialistInfos()):
   if gc.getSpecialistInfo(i).isVisible():assert labels['CitizenCount'+str(i)]==interface.aFontList[4]+str(city.getSpecialistCount(i)),'HUD specialist label differs'
  states=dict([(args[0],args[1]) for name,args in screen.calls if name=='setState'])
  assert bool(states['AutomateCitizens'])==bool(city.isCitizensAutomated()),'HUD governor state differs'
  for i in xrange(gc.getNumEmphasizeInfos()):
   if interface.bCityScreen or i<gc.getNumEmphasizeInfos()-2:assert bool(states['Emphasize'+str(i)])==bool(city.AI_isEmphasize(i)),'HUD priority state differs'
  assert rawWitness()==previewWitness,'HUD rebuild changed raw simulation'
  write('preview-render-ready.txt',repr((allocation(city),screen.calls))+'\n')
 except:status('ERROR '+traceback.format_exc());raise

def beforePublication(args):
 if stage==2:write('completed-world-citizens.txt',repr(witness())+'\n')

def finishActions():
 global stage,lastTurn,frames
 gc=CyGlobalContext();turn=gc.getGame().getGameTurn();assert turn==startTurn+1,'Extra End Turn required'
 rows=[]
 for cityId,specialist,plot in choices:
  city=gc.getPlayer(owner).getCity(cityId);rows.append((cityId,allocation(city),economy(city)))
 write('same-turn-merge.txt',repr(rows)+'\n')
 # gameUpdate precedes ordinary AI_updateAssignWork maintenance. A synchronous
 # doTurn already ran that maintenance before this callback; Fluid has just
 # published at the top of update. Close the city and sample both arms after
 # equal ordinary idle updates, including untouched cities' pending governors.
 CyInterface().clearSelectedCities();lastTurn=turn;stage=5;frames=0
 status('MERGED; waiting for the ordinary post-turn maintenance boundary')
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
   rows.append(('ALLOCATION',i,city.getID(),allocation(city),economy(city)))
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
 text='\n'.join(map(repr,rows))+'\n'
 write('world-%d.txt'%turn,text)
 reference=os.environ.get('FLUID_QUEUE_CONTROL')
 if MODE=='fluid' and reference:
  assert open(os.path.join(reference,'world-%d.txt'%turn)).read()==text,'First world/RNG mismatch T%d; stopping before the next turn'%turn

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
   if not pendingAction:
    # Same wire FIFO in one update, matching publication without extra idle
    # governor updates interleaved between individual commands.
    for action in actions:perform(action,False)
    pendingAction=True;actionFrames=0;return
   actionFrames+=1
   if actionFrames<5:return
   finishActions();return
  if stage==4:
   frames+=1
   if frames==10:requestEndTurn()
   if game.getGameTurn()>lastTurn:
    # Game update is reached after the background job has published.
    assert game.getGameTurn()==lastTurn+1,'Skipped world boundary'
    lastTurn=game.getGameTurn();stage=5;frames=0
  if stage==5:
   frames+=1
   if frames<5:return
   snapshot(lastTurn);frames=0;stage=4
   if lastTurn==startTurn+3:
    finished=True;status('COMPLETE preview, same-turn merge and two later world turns')
   else:status('MATCHED maintenance boundary T%d; advancing one world turn'%lastTurn)
 except:
  finished=True;status('ERROR '+traceback.format_exc());raise
