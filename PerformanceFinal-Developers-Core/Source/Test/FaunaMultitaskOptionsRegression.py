"""Fluid option persistence and invariant legacy NPC behavior for player releases."""
from pathlib import Path
import json,os,re,subprocess,xml.etree.ElementTree as ET
from NativeRegression import ROOT,function,compile_and_run,native_sdk
source=(ROOT/'Sources/FaunaMultitask.cpp').read_text()
cfg=ET.parse(ROOT/'Assets/Config/BUG Main Interface.xml').getroot()
options=cfg.find('options');assert options.get('file')=='BUG Main Interface.ini'
assert options.find(".//option[@id='UseMultitasking']") is None
entry=options.find(".//option[@id='DynamicTurns']")
assert entry is not None and entry.attrib==dict(id='DynamicTurns',key='DynamicTurns',type='boolean',default='True')
screen=(ROOT/'Assets/Python/BUG/BugOptionsScreen.py').read_text()
assert 'getBugOptionBOOL("MainInterface__UseMultitasking"' not in (ROOT/'Sources/CvGlobals.cpp').read_text()
cpp='#include <cassert>\n#include <cstdlib>\n'+function(source,'static int mode()')+'\nint main(){const char* values[]={"0","1","2","","garbage"};for(int i=0;i<5;++i){_putenv((std::string("C2C_FAUNA_MULTITASK=")+values[i]).c_str());assert(mode()==0);}puts("PASS legacy NPC mode remains zero for every old developer override");}\n'
compile_and_run('#include <string>\n#include <cstdio>\n'+cpp,'fluid_legacy_npc_policy')
deps=native_sdk().parent;env=dict(os.environ)
env['PATH']=str(native_sdk()/'bin')+os.pathsep+env['PATH']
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
program+="t=BugGeneralOptionsTab(object());t.create(object())\nassert ('ViewLeft','MainInterface__EnableGraphicalPaging') in t.checks\nassert t.checks.count(('ViewRight','MainInterface__DynamicTurns'))==1;assert len([n for c,n in t.checks if n=='MainInterface__UseMultitasking'])==0\n"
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
print('PASS Fluid option, retired NPC mode cannot be reactivated, and actual Python2.4 BUG persistence/UI execution')
