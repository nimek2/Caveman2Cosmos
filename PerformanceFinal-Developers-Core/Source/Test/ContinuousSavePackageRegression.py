"""Validate actual packaged BUG wiring, including the initially missing XML."""
import argparse,ast
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import ZipFile

parser=argparse.ArgumentParser();parser.add_argument('archive',type=Path);args=parser.parse_args()
with ZipFile(args.archive) as archive:
 names=set(archive.namelist())
 config='Assets/Config/AutoSave.xml'
 assert config in names, 'BUG draws Missing instead of a checkbox: AutoSave.xml absent from package'
 root=ET.fromstring(archive.read(config))
 assert root.get('id')=='AutoSave'
 options=[x for x in root.iter('option') if x.get('id')=='ContinuousSave']
 assert len(options)==1 and options[0].get('type')=='boolean' and options[0].get('default')=='True'
 v5=[x for x in root.iter('option') if x.get('id')=='UseV5Format']
 assert len(v5)==1 and v5[0].get('type')=='boolean' and v5[0].get('default')=='False'
 assert any(x.get('module')=='ContinuousSaves' and x.get('function')=='init' for x in root.iter('init'))
 init=ET.fromstring(archive.read('Assets/Config/init.xml'))
 assert any(x.get('mod')=='AutoSave' for x in init.iter('load'))
 ui=archive.read('Assets/Python/BUG/Tabs/BugGeneralOptionsTab.py').decode('utf-8-sig')
 assert ui.count('self.addCheckbox(screen, center, "AutoSave__ContinuousSave")')==1
 assert ui.count('self.addCheckbox(screen, center, "AutoSave__UseV5Format")')==1
 assert ui.index('"AutoSave__UseV5Format"')<ui.index('"AutoSave__ContinuousSave"')
 texts=ET.fromstring(archive.read('Assets/XML/GameText/ContinuousSaves_CIV4GameText.xml'))
 for node in texts.iter():node.tag=node.tag.split('}')[-1]
 keys={node.findtext('Tag'):node.findtext('English') for node in texts.findall('TEXT')}
 assert keys['TXT_KEY_BUG_OPT_AUTOSAVE__CONTINUOUSSAVE_TEXT']=='Continuous Saves'
 assert keys['TXT_KEY_BUG_OPT_AUTOSAVE__USEV5FORMAT_TEXT']=='Use V5 format'
 assert 'When disabled' in keys['TXT_KEY_BUG_OPT_AUTOSAVE__USEV5FORMAT_HOVER']
 assert 'eight consecutive' in keys['TXT_KEY_BUG_OPT_AUTOSAVE__CONTINUOUSSAVE_HOVER']
 assert 'Saves\\single\\continuous' in keys['TXT_KEY_BUG_OPT_AUTOSAVE__CONTINUOUSSAVE_HOVER']
 controller=archive.read('Assets/Python/Contrib/ContinuousSaves.py').decode('utf-8-sig')
 assert "addEventHandler('BeginActivePlayerTurn'" not in controller
 assert 'def backgroundAutoSave(argsList):' in archive.read('Assets/Python/EntryPoints/CvAppInterface.py').decode('utf-8-sig')
 print('PASS actual ZIP: opt-in V5 checkbox, independent continuous option, initialization/event registration, translated labels and eight-turn tooltip')
