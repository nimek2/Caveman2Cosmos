"""Actual old/new Python handler; compatible with the game's Python 2.4."""
import sys
try:
    TEST_SOURCE
except NameError:
    TEST_SOURCE,TEST_BASELINE=sys.argv[1:3]
try:
    xrange
except NameError:
    xrange=range

def read(path):
    f=open(path,'r')
    try: return f.read().replace('\r','')
    finally: f.close()

def method(path):
    source=read(path)
    start=source.index('\tdef canBuild(')
    end=source.index('\n\tdef ',start)
    return source[start:end]

class ModderGameOptionTypes:
    MODDERGAMEOPTION_GREATER_GREAT_FARMER=3
class Build:
    def __init__(self,name): self.name=name
    def getType(self): return self.name
class Context:
    builds=[Build(n) for n in ['BUILD_ROAD','BUILD_RAILROAD','BUILD_MINE','BUILD_BONUS_WHEAT','BUILD_BONUS_UNKNOWN','BUILD_BONUS_CORN']]
    flags=mapReads=infoReads=0
    def getNumBuildInfos(self): return len(self.builds)
    def getBuildInfo(self,i):
        self.infoReads+=1
        return self.builds[i]
    def getInfoTypeForString(self,name): return {'BONUS_WHEAT':11,'BONUS_CORN':12}.get(name,-1)
    def getMap(self): self.mapReads+=1;return self
    def plot(self,x,y):
        assert (x,y)==(9,12)
        if self.flags&1: return None
        return self
    def getBonusType(self,team):
        assert team==-1
        if self.flags&2: return 4
        return -1
    def isWater(self): return bool(self.flags&4)
    def getPlayer(self,owner): assert owner==2;return self
    def getNumAvailableBonuses(self,bonus): assert bonus in (11,12);return int(bool(self.flags&8))
    def getModderGameOption(self,option): assert option==3;return bool(self.flags&16)
    def canHaveBonus(self,bonus,ignore): assert bonus in (11,12) and not ignore;return bool(self.flags&32)
GC=GAME=Context()
exec(compile('class Before:\n'+method(TEST_BASELINE),'baseline-canBuild','exec'))
exec(compile('class After:\n\t_bonusBuilds=None\n'+method(TEST_SOURCE),'current-canBuild','exec'))
before,after=Before(),After()
checked=0
for flags in xrange(64):
    GC.flags=flags
    for build in xrange(6):
        expected=before.canBuild((9,12,build,2))
        actual=after.canBuild((9,12,build,2))
        assert expected==actual,(flags,build,expected,actual)
        checked+=1
GC.mapReads=GC.infoReads=0
for i in xrange(10000): assert after.canBuild((9,12,i%3,2))==-1
assert GC.mapReads==0 and GC.infoReads==0
print('PASS %d actual old/new canBuild decisions; bonus placement, missing plots, water/resources and farmer option preserved; 10000 ordinary queries make zero map/build-info wrapper calls after indexing' % checked)
