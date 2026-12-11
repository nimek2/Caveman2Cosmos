# Python 2.4; loaded only by the isolated native game runner.
from CvPythonExtensions import *
import os,time,traceback
OUT=os.environ['FLUID_UNIT_OUTPUT'];KIND=int(os.environ['FLUID_UNIT_KIND'])
ready=False;stage=0;frames=0;started=0;turn=-1
def status(text):
 f=open(os.path.join(OUT,'status.txt'),'w')
 try:f.write(text+'\n')
 finally:f.close()
def onLoad(args):CyInterface().setPausedPopups(False)
def onInterfaceReady():
 global ready
 ready=True;CyInterface().setPausedPopups(False);status('LOADED unit fixture')
def buffered(args):
 try:assert CyGlobalContext().getGame().inputFluidUnitPreviewTest()
 except:status('ERROR '+traceback.format_exc());raise
def frame(args):
 try:assert CyGlobalContext().getGame().frameFluidUnitPreviewTest()
 except:status('ERROR '+traceback.format_exc());raise
def onUpdate(args):
 global stage,frames,started,turn
 if not ready or stage==4:return
 try:
  gc=CyGlobalContext();game=gc.getGame()
  if not game.isFinalInitialized():return
  if stage==0:
   if not os.path.exists(os.path.join(OUT,'start-test.txt')) or not Win32.isRenderWindowReady():
    status('READY activate the private game and create start-test.txt');return
   import BugOptions,BugCore,CvEventInterface
   BugCore.game.AutoSave.setContinuousSave(False)
   option=BugOptions.getOption('MainInterface__DynamicTurns')
   if option is not None:option.setValue(True)
   gc.refreshOptionsBUG()
   assert game.recalculateModifiersForBenchmark(),'Full recalculation failed'
   assert game.getAIAutoPlay(game.getActivePlayer())==0,'Human fixture required'
   game.prepareFluidUnitPreviewTest(KIND)
   CyInterface().setPausedPopups(True)
   events=CvEventInterface.getEventManager()
   events.addEventHandler('worldWorkerBufferedInput',buffered)
   events.addEventHandler('worldWorkerUnitPreviewFrame',frame)
   turn=game.getGameTurn();stage=1;frames=0;status('PREPARED unit fixture')
   return
  if stage==1:
   frames+=1
   if frames<90:return
   if not Win32.isRenderWindowReady() or not game.beginFluidUnitPreviewTest():return
   stage=2;started=time.time()
   status('RUNNING buffered animation case '+str(KIND));return
  if stage==2:
   assert time.time()-started<180,'Animation or mission publication timed out'
   if game.reportFluidUnitPreviewTest()==1:
    assert game.getGameTurn()==turn+1,'Unexpected extra world turn'
    stage=4
    if KIND==0:status('COMPLETE camera demo 0: Fluid ended during movement; one command and one merge')
    else:status('COMPLETE camera demo %d: movement, discovery, combat; two commands and one merge'%KIND)
 except:
  stage=4;status('ERROR '+traceback.format_exc());raise
