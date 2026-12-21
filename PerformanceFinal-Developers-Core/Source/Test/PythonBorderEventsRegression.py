"""Run the six actual Python event methods against their former map scans."""
from pathlib import Path
import random,re,subprocess,types
ROOT=Path(__file__).resolve().parents[1]
path='Assets/Python/EntryPoints/CvRandomEventInterface.py'
before=subprocess.check_output(['git','show','7f9e9c8f8:'+path],cwd=ROOT).decode('latin1')
after=(ROOT/path).read_text('latin1')
names=['canTriggerTheBuccaneers','applyTheBuccaneers1','canTriggerBlackbeard','applyBlackbeard1','canTriggerStedeBonnet','applyStedeBonnet1']
def method(text,name):
 start=text.index('def '+name+'(');end=text.find('\ndef ',start+1)
 return text[start:end if end>=0 else len(text)]
class Names:
 def __getattr__(self,name):return name
class Unit:
 def __init__(self,record):self.record=record
 def setName(self,name):self.record.append(('name',name))
 def setHasPromotion(self,promo,value):self.record.append(('promotion',promo,value))
class Player:
 def __init__(self,world,owner):self.world=world;self.owner=owner
 def getTeam(self):return self.owner%3
 def isAlive(self):return True
 def getUnitCount(self,kind):return self.world.navy
 def initUnit(self,*args):
  row=['unit',self.owner,*args];self.world.spawned.append(row);return Unit(row)
class Team:
 def __init__(self,world):self.world=world
 def isHasTech(self,tech):return self.world.tech
class Plot:
 def __init__(self,world,index,owner,water,lake,blocked,units):
  self.world=world;self.index=index;self.owner=owner;self.water=water;self.lake=lake;self.blocked=blocked;self.units=units
 def getOwner(self):return self.owner
 def isWater(self):return self.water
 def isLake(self):return self.lake
 def isImpassable(self):return self.blocked
 def getNumUnits(self):return self.units
 def getX(self):return self.index%9
 def getY(self):return self.index//9
 def area(self):return self
 def getCitiesPerPlayer(self,player):return self.world.hasCities
 def isAdjacentPlayer(self,player,landOnly):
  for dy in (-1,0,1):
   for dx in (-1,0,1):
    if not(dx or dy):continue
    x=(self.getX()+dx)%9;y=self.getY()+dy
    if 0<=y<7:
     p=self.world.tiles[y*9+x]
     if p.owner==player and (not landOnly or not p.water):return True
  return False
class World:
 def __init__(self,seed):
  rng=random.Random(seed);self.size=seed%6;self.barbs=seed%17==0;self.tech=seed%13!=0
  self.navy=seed%11==0;self.hasCities=seed%7!=0;self.seed=seed;self.randomCalls=[];self.spawned=[]
  self.tiles=[Plot(self,i,rng.choice([-1,-1,0,1,2]),rng.choice([False,True]),rng.randrange(8)==0,rng.randrange(7)==0,rng.randrange(5)==0) for i in range(63)]
 def getMap(self):return self
 def getWorldSize(self):return self.size
 def getPlayer(self,owner):return Player(self,owner)
 def getTeam(self,owner):return Team(self)
 def getInfoTypeForString(self,key):
  if key.startswith('WORLDSIZE_'):return ['DUEL','TINY','SMALL','STANDARD','LARGE','HUGE'].index(key[10:])
  return key
 def getMAX_PC_PLAYERS(self):return 3
 def getBARBARIAN_PLAYER(self):return 3
 def isOption(self,option):return self.barbs
 def plots(self):return self.tiles[:]
 def numPlots(self):return len(self.tiles)
 def plotByIndex(self,index):return self.tiles[index]
 def getUnownedBorderPlotIndices(self,player,water):
  # Native cache equivalence is checked separately by PlayerBorderCacheFixture.
  return [p.index for p in self.tiles if p.owner==-1 and p.water==water and p.isAdjacentPlayer(player,True)]
 def getSorenRandNum(self,n,label):
  self.randomCalls.append((n,label));self.seed=(1664525*self.seed+1013904223)&0xffffffff;return self.seed%n
def run(text,name,seed,owner):
 world=World(seed);env=dict(GC=world,GAME=world,GameOptionTypes=Names(),UnitAITypes=Names(),DirectionTypes=Names(),xrange=lambda n:range(int(n)))
 exec(compile(method(text,name),name,'exec'),env)
 result=env[name]([types.SimpleNamespace(ePlayer=owner)]*2)
 return result,world.randomCalls,world.seed,world.spawned
for seed in range(300):
 for owner in range(3):
  for name in names:assert run(before,name,seed,owner)==run(after,name,seed,owner),(name,seed,owner)
interface=(ROOT/'Sources/CyMapInterface.cpp').read_text('latin1')
assert '.def("getUnownedBorderPlotIndices", &CyMap::getUnownedBorderPlotIndices' in interface
print('PASS: 5400 event comparisons; checks, selected plots, RNG draws, spawned units, names and promotions unchanged')
