import sys,types
ROOT=globals().get('C2C_MINIMAP_TEST_ROOT')
if not ROOT:ROOT=__file__.replace('\\','/').rsplit('/Test/',1)[0]
ext=types.ModuleType('CvPythonExtensions');sys.modules['CvPythonExtensions']=ext
class World:
 bounds=(90.5,40.5,110.5,50.5)
 view=(75,30,40,26,100,45)
 samples=0
 def getMinimapCameraBounds(self):self.samples+=1;return self.bounds
 def getViewportMinimapView(self):return self.view
 def isWrapX(self):return True
 def isWrapY(self):return False
world=World()
class Game:
 def getCurrentMap(self):return 0
 def getActiveTeam(self):return 0
class GC:
 def getGame(self):return Game()
 def getMapByIndex(self,i):return world
 def getInfoTypeForString(self,n):return 1
ext.CyGlobalContext=GC;ext.CyArtFileMgr=lambda:None;ext.HitTestTypes=ext.WidgetTypes=None
m=types.ModuleType('ViewportMinimap');execfile(ROOT+'/Assets/Python/Screens/ViewportMinimap.py',m.__dict__)
clock=[0];m.time=types.ModuleType('time');m.time.clock=lambda:clock[0]
class Screen:
 def __init__(self):self.lines={}
 def addLineGFC(self,parent,name,*args):self.lines[name]=args
 def removeLineGFC(self,parent,name):del self.lines[name]
screen=Screen();view=m.ViewportMinimap();view.rect=(0,0,300,200);view.context=(0,0,300,200);view.visible=True
view.sampleCamera();view.drawOutline(screen,world,300,200)
first=[screen.lines['ViewportMinimapOutlineLine%d'%i] for i in xrange(4)]
assert first[0][:4]==(90,149,110,149),first
assert len(screen.lines)==10 # Two inward frame strokes and the existing center cross.
assert screen.lines['ViewportMinimapOutlineLine4'][:4]==(91,150,109,150)
view.sampleCamera();assert world.samples==1,'Sampling not throttled'
clock[0]=1;world.bounds=(95,43,105,48);view.sampleCamera();view.drawOutline(screen,world,300,200)
second=[screen.lines['ViewportMinimapOutlineLine%d'%i] for i in xrange(4)]
assert second[0][:4]==(95,152,104,152) and second[0][2]-second[0][0]<first[0][2]-first[0][0],second
# Same loaded viewport, larger camera footprint after zooming out.
clock[0]=2;world.bounds=(80,35,120,60);view.sampleCamera();view.drawOutline(screen,world,300,200)
assert screen.lines['ViewportMinimapOutlineLine0'][:4]==(80,140,119,140)
# A shifted viewport must not display an old sample as if it were current.
world.view=(95,30,40,26,115,45);view.drawOutline(screen,world,300,200)
assert not [k for k in screen.lines if 'OutlineLine' in k]
clock[0]=3;world.bounds=();view.sampleCamera();view.drawOutline(screen,world,300,200)
assert not [k for k in screen.lines if 'OutlineLine' in k],'Viewport-size fallback'
assert len(m.cameraRectangles((0,0,100,80),100,80,(-3,-2,4,5),True,True))==4
assert m.cameraRectangles((0,0,100,80),100,80,(-3,-2,4,5),False,False)==[(0,75,3,79)]
assert m.cameraRectangles((0,0,100,80),100,80,(105,0,110,5),False,False)==[]
assert m.cameraRectangles((0,0,100,80),100,80,(-100,-100,200,200),True,True)==[(0,0,99,79)]
print 'PASS actual Python 2.4 camera outline: zoom, same-viewport camera moves, sample phase/throttle, stale/invalid cleanup, wrapping and finite-map clipping'
