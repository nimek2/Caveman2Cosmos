"""BUG persistence/UI contracts and real native mode/dispatch lifecycle."""
from pathlib import Path
import json,os,re,subprocess,xml.etree.ElementTree as ET
from NativeRegression import ROOT,function,compile_and_run

source=(ROOT/'Sources/FaunaMultitask.cpp').read_text()
cfg=ET.parse(ROOT/'Assets/Config/BUG Main Interface.xml').getroot()
options=cfg.find('options');assert options.get('file')=='BUG Main Interface.ini'
entry=options.find(".//option[@id='UseMultitasking']")
assert entry is not None and entry.attrib==dict(id='UseMultitasking',key='UseMultitasking',type='boolean',default='True')
texts=ET.parse(ROOT/'Assets/XML/GameText/Multitasking_CIV4GameText.xml').getroot()
for e in texts.iter():e.tag=e.tag.rsplit('}',1)[-1]
labels={e.findtext('Tag'):e for e in texts}
assert labels['TXT_KEY_BUG_OPT_MAININTERFACE__USEMULTITASKING_TEXT'].findtext('English')=='Use multitasking'
assert 'same planning' in labels['TXT_KEY_BUG_OPT_MAININTERFACE__USEMULTITASKING_HOVER'].findtext('English')
assert all(e.findtext('Polish') for e in labels.values())
screen=(ROOT/'Assets/Python/BUG/BugOptionsScreen.py').read_text()
assert '.def("refreshOptionsBUG", &CyGlobalContext::refreshOptionsBUG' in (ROOT/'Sources/CvPythonGlobalContextLoader.cpp').read_text()
assert 'refreshOptionsBUG();' in function((ROOT/'Sources/CvGlobals.cpp').read_text(),'void cvInternalGlobals::setIsBug(')
assert 'getBugOption' not in source and 'Cy::' not in function(source,'static int mode()')
assert 'mode()' not in function(source,'static unsigned __stdcall execute(')

cpp=r'''
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <map>
typedef void* HANDLE;const int MAP_EARTH=0,MPOPTION_SIMULTANEOUS_TURNS=1,CURRENT_MAP=0;
struct Game{bool network,simultaneous,team,pbem,hotseat;
 Game():network(false),simultaneous(false),team(false),pbem(false),hotseat(false){}
 bool isNetworkMultiPlayer()const{return network;}bool isMPOption(int)const{return simultaneous;}
 bool isSimultaneousTeamTurns()const{return team;}bool isPbem()const{return pbem;}bool isHotSeat()const{return hotseat;}};
struct Map{int type;Map():type(MAP_EARTH){}int getType()const{return type;}};
struct Globals{Game game;Map map;Game&getGame(){return game;}Map&getMap(){return map;}}GC;
bool configured=true,hasKey=false;
bool getBugOptionBOOL(const char*id,bool fallback){return !strcmp(id,"MainInterface__UseMultitasking")&&hasKey?configured:fallback;}
int getBugOptionINT(const char*,int fallback){return fallback;}
int gPlayerLogLevel,gTeamLogLevel,gCityLogLevel,gUnitLogLevel;bool gMiscLogging;
namespace WorldTurn{void setDynamicTurns(bool){}}
namespace OutputRatios{void setBaseOutputWeights(int,int,int){}}
struct cvInternalGlobals{bool m_bGraphicalPaging,m_bMinimizeAITurnSlices;void refreshOptionsBUG();};
namespace FaunaKernel{struct Packet{int turn,map;std::vector<int>animals;Packet():turn(0),map(0){}};int preparations=0;void prepareStorage(Packet&){++preparations;}}
namespace FaunaMultitask {
'''
a=source.index('    static bool requestedMultitasking');b=source.index('    static __int64 clockNow()',a)
cpp+=source[a:b]
cpp+=r'''
__int64 tick=0;__int64 clockNow(){return ++tick;}
struct Job{FaunaKernel::Packet packet;HANDLE thread;bool persistentDispatch,ready,valid;__int64 workerTicks,launchedAt,finishedAt;
 Job():thread(NULL),persistentDispatch(false),ready(false),valid(false),workerTicks(0),launchedAt(0),finishedAt(0){}}animals;
std::map<int,int>pending;int pendingTurn=-1;std::vector<int>deferredSpawns,deferredPlayers;
bool active=false,queuedBarbarianCreation=false;unsigned deferred=0,rejected=0,threadLaunches=0,inlineFallbacks=0,workerDispatches=0;
__int64 captureTicks=0,classicCaptureTicks=0,dispatchTicks=0;int captureCalls=0,threadAttempts=0,inlineCalls=0;bool failThread=false;
unsigned __stdcall execute(void*){++inlineCalls;return 0;}
unsigned long _beginthreadex(void*,unsigned,unsigned(__stdcall*)(void*),void*,unsigned,unsigned*){++threadAttempts;return failThread?0:1;}
// This fixture covers BUG/mode policy through the historical A/B dispatch;
// FaunaPersistentWorkerRegression exercises the real sleeping worker/dispatch.
bool usePersistentWorker(){return false;}
struct PersistentWorker{bool submit(unsigned(__stdcall*)(void*),void*,bool&){assert(false);return false;}}persistentWorker;
void reset(Job& j){j=Job();}
void captureSpawns(){++captureCalls;}void captureAnimals(int){animals.packet.animals.resize(pending.size());}
void captureClassicBarbarianInputs(FaunaKernel::Packet&){}
'''
cpp+=function(source,'static void start(')+'\n'+function(source,'void beginRound(')+'\n}\n'
cpp+=function((ROOT/'Sources/CvGlobals.cpp').read_text(),'void cvInternalGlobals::refreshOptionsBUG(')+'\n'
cpp+=r'''
using namespace FaunaMultitask;
void completeJob(){animals.thread=NULL;active=false;}
int main(){
 const int forced=environmentMode();cvInternalGlobals globals;
 assert(mode()==(forced<0?2:forced));
 globals.refreshOptionsBUG();assert(requestedMultitasking); // Missing INI key uses true.
 hasKey=true;configured=false;globals.refreshOptionsBUG();assert(!requestedMultitasking);
 int previous=mode();
 // Unsupported game types must not latch, dispatch, or consume tickets.
 for(int flag=0;flag<6;++flag){GC.game=Game();GC.map.type=MAP_EARTH;
  if(flag==0)GC.map.type=1;if(flag==1)GC.game.network=true;if(flag==2)GC.game.simultaneous=true;
  if(flag==3)GC.game.team=true;if(flag==4)GC.game.pbem=true;if(flag==5)GC.game.hotseat=true;
  pending[9]=9;beginRound(1);assert(!active&&mode()==previous&&pending.size()==1);
 }
 GC.game=Game();GC.map.type=MAP_EARTH;
 for(int turn=1;turn<=1000;++turn){
  completeJob();configured=(turn%2)==0;globals.refreshOptionsBUG();
  assert(mode()==previous);pendingTurn=turn;pending.clear();pending[1]=1;pending[2]=2;
  const int threads=threadAttempts,inlines=inlineCalls;failThread=(turn%5)==0;
  beginRound(turn);
  const int expected=forced<0?(configured?2:1):forced;
  assert(mode()==expected);
  if(!expected){assert(!active&&pending.size()==2&&threadAttempts==threads&&inlineCalls==inlines);continue;}
  assert(active&&pending.empty()&&animals.packet.animals.size()==2);
  if(expected==1)assert(threadAttempts==threads&&inlineCalls==inlines+1);
  else assert(threadAttempts==threads+1&&inlineCalls==inlines+(failThread?1:0));
  // Closing BUG while a job is active cannot change its mode or consume a new ticket.
  configured=!configured;globals.refreshOptionsBUG();pending[3]=3;
  const int starts=threadAttempts+inlineCalls;
  beginRound(turn+1);
  assert(mode()==expected&&pending.size()==1&&threadAttempts+inlineCalls==starts);
  previous=expected;
 }
 // Overrides are captured once, so a later environment edit cannot switch a live job.
 previous=mode();_putenv("C2C_FAUNA_MULTITASK=0");assert(mode()==previous);
 puts("PASS native BUG refresh, default ON, round latch, mid-job changes, dispatch/fallback and unsupported-game guards.");
}
'''
saved=os.environ.pop('C2C_FAUNA_MULTITASK',None)
try:compile_and_run(cpp,'fauna_multitasking_options')
finally:
 if saved is not None:os.environ['C2C_FAUNA_MULTITASK']=saved
exe=ROOT/'Build/NativeAIRegression/fauna_multitasking_options.exe'
env=dict(os.environ)
common=Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=ROOT,text=True).strip())
if not common.is_absolute():common=ROOT/common
deps=common.resolve().parent/'Build/deps'
env['PATH']=str(deps/'Microsoft Visual C++ Toolkit 2003/bin')+os.pathsep+env['PATH']
for value in ('0','1','2','','garbage','3','-1','01','2x',' 2'):
 env['C2C_FAUNA_MULTITASK']=value
 result=subprocess.run([str(exe)],env=env,capture_output=True)
 assert result.returncode==0,(value,result.stdout,result.stderr)

# Execute the real tab creation and close methods with the real Python2.4 parser.
stage=ROOT/'Build/FaunaMultitaskingOptionsTests';(stage/'Test').mkdir(parents=True,exist_ok=True)
tab=(ROOT/'Assets/Python/BUG/Tabs/BugGeneralOptionsTab.py').read_text()
def method(text,name):
 m=re.search(r'(?ms)^\tdef '+name+r'\(.*?(?=^\tdef |\Z)',text);assert m
 return ''.join(line[1:] if line.startswith('\t') else line for line in m.group().splitlines(True))
program=r'''
class Base:
 def __init__(self,name,title):assert (name,title)==('General','General');self.checks=[]
 def createTab(self,screen):pass
 def createMainPanel(self,screen):return 'Main'
 def addOneColumnLayout(self,screen,panel):return 'Column'
 def addThreeColumnLayout(self,screen,column,name,expand):return 'Left','Center','Right'
 def addTwoColumnLayout(self,screen,column,name,expand):return 'ViewLeft','ViewRight'
 def addLabel(self,screen,column,name,text):pass
 def addTextDropdown(self,screen,left,right,name,flag):pass
 def addIntDropdown(self,screen,left,right,name,flag):pass
 def addSpacer(self,screen,column,name):pass
 def addTextEdit(self,screen,left,right,name,flag):pass
 def addCheckbox(self,screen,column,name):self.checks.append((column,name))
class Tabs:BugOptionsTab=Base
BugOptionsTab=Tabs()
'''
program+='exec '+repr(tab[tab.index('class BugGeneralOptionsTab'):])+'\n'
program+="t=BugGeneralOptionsTab(object());t.create(object())\nassert ('ViewLeft','MainInterface__EnableGraphicalPaging') in t.checks\nassert t.checks.count(('ViewRight','MainInterface__UseMultitasking'))==1\n"
program+='\n'+method(screen,'close')+'\n'
program+=r'''
events=[]
class Options:
 def write(self):events.append('persist')
class Control:
 def destroy(self):events.append('destroy')
class Context:
 def refreshOptionsBUG(self):events.append('refresh')
def CyGlobalContext():return Context()
class Screen:pass
for control in (None,Control()):
 events[:]=[];s=Screen();s.options=Options();s.pTabControl=control;close(s)
 assert events[0]=='persist' and events[-1]=='refresh'
 if control is not None:assert events==['persist','destroy','refresh'] and s.pTabControl is None
print 'PASS Python2.4: actual BUG tab places checkbox beside paging; close persists settings before native refresh.'
'''
(stage/'Test/UnitPromotionPanelUI24.py').write_text(program,encoding='ascii')
# The shared Python2.4 runner also loads the stack-help slot. This suite
# exercises BUG options only; supply that unrelated slot explicitly.
(stage/'Test/UnitStackHelpUI24.py').write_text('pass\n',encoding='ascii')
runner=ROOT/'Build/UnitPromotionPanelTests/Python24.exe'
assert runner.is_file(),'Run UnitPromotionPanelRegression once to build the retained Python2.4 runner.'
env.pop('C2C_FAUNA_MULTITASK',None);env['PATH']=str(deps/'Python24/libs')+os.pathsep+env['PATH']
result=subprocess.run([str(runner)],cwd=stage,env=env,capture_output=True)
(stage/'result.log').write_bytes(result.stdout+result.stderr)
assert result.returncode==0,(result.stdout,result.stderr)
print(result.stdout.decode(errors='replace'))
print('PASS option XML/English-Polish labels, persistence/bootstrap, 11000 native round-switch cases and Python2.4 UI execution; no game/save changes.')
