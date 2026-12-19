"""Compile the shared lists, city assignment branch and actual round guard."""
from pathlib import Path
import xml.etree.ElementTree as ET
import os, shlex, subprocess, sys, tempfile, struct, re

here=Path(__file__).resolve().parent
root=here.parents[1]
src=root/'Sources'
def read(name):
    return (src/(name+'.cpp')).read_text('latin1')

def guard(key,ns,previous):
    xml=ET.parse(root/'Assets/Config/BUG Main Interface.xml')
    opt,=xml.findall("./options[@id='MainInterface']/section[@id='Main']/option[@id='"+key+"']")
    assert opt.get('type')=='boolean' and opt.get('default')=='False' and opt.get('get')=='is'+key
    tab=(root/'Assets/Python/BUG/Tabs/BugGeneralOptionsTab.py').read_text()
    assert '__'+previous+'")\n\t\tself.addCheckbox(screen, right, "MainInterface__'+key+'")' in tab
    text=ET.parse(root/('Assets/XML/GameText/'+key+'_CIV4GameText.xml'))
    for suffix in ('TEXT','HOVER'):
        entry,=[e for e in text.getroot() if e[0].text=='TXT_KEY_BUG_OPT_MAININTERFACE__'+key.upper()+'_'+suffix]
        for language in ('English','Polish'):assert entry.findtext('{http://www.firaxis.com}'+language)
    game=read('CvGame')
    assert game.count(ns+'::reset();')==3 and ns+'::reset();' in read('CvMap')
    a=game.index(ns+'::beginRound(')
    return game[a:game.index(';',a)+1]

def export(data,target):
    sys.path.insert(0,str(here.parent/'SmartMapProcessing'))
    import layout, sunlight
    layout.export(data,target)
    units=sunlight.records(data,'CvUnit')
    rows=[]
    for ix,pos in enumerate(units):
        p,x,y=(sunlight.field(data,units[0],pos,b'CvUnit::'+key,'i') for key in (b'm_eOwner',b'm_iX',b'm_iY'))
        if not(1<=p<=39 and x>=0 and y>=0):continue
        end=units[ix+1] if ix+1<len(units) else len(data)
        # CvUnit::write terminator, then three raw integers in CvUnitAI::write.
        match,=re.finditer(b'\xfe\xff\xff\xff\x00\x00(.{12})\xdb\x04\0\0',data[pos:end],re.S)
        role=struct.unpack('<iii',match[1])[1]
        if role in (3,23):rows.append((p,x,y,role))
    assert len(rows)==626 and sum(r[-1]==3 for r in rows)==374
    with target.open('ab') as out:
        for row in rows:out.write(struct.pack('<4i',*row))

def run():
    game=guard('SmartWorkerManagement','WorkerJobs','SmartMapProcessing')
    ai=read('CvUnitAI')
    for kind in ('ROAD','CONNECTION','IRRIGATION','RESOURCE','OUTPOST','YIELD_ROAD'):assert 'WorkerJobs::'+kind in ai
    assert 'WorkerJobs::LAND_BONUS' in read('CvWorkerService')
    assert read('CvPlot').count('WorkerJobs::changed(*this)')>=6
    assert 'WorkerJobs::changedCity' in read('CvCityAI')
    a=ai.index('BuildTypes eBestBuild', ai.index('bool CvUnitAI::AI_bestCityBuild('))
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        (folder/'guard.inc').write_text(game)
        (folder/'city.inc').write_text(ai[a:ai.index('\n}',a)])
        # Adapt the old MSVC iterator binding to standard C++ for this fixture.
        header=(src/'CvReachablePlotSet.h').read_text('latin1')
        body=read('CvReachablePlotSet')
        code=body[body.index('CvReachablePlotSet::const_iterator::const_iterator'):body.index('bool CvReachablePlotSet::canMoveBetweenWithFlags')]
        code+=body[body.index('void CvReachablePlotSet::enumerateReachablePlotsInternal'):]
        for name,text in [('reachable.h',header),('reachable.inc',code)]:
            (folder/name).write_text(text.replace('::const_iterator& itr)', '::const_iterator itr)'))
        for name in ('jobs','reachable'):
            extra=['-Wno-deprecated-copy'] if name=='reachable' else []
            subprocess.run([os.getenv('CXX','g++'),'-std=c++14','-Wall','-Wextra','-Werror','-O2',
                *extra,*shlex.split(os.getenv('CXXFLAGS','')),'-I'+str(src),'-I'+tmp,
                str(here/(name+'.cpp')),'-o',str(folder/name)],check=True)
        subprocess.run([str(folder/'reachable')],check=True)
        if len(sys.argv)>1:
            sys.path.insert(0,str(here.parent/'PhasedTurns'))
            import sunlight
            sunlight.export=export
            sunlight.main(Path(sys.argv[1]),folder/'tasks.bin')
        subprocess.run([str(folder/'jobs')]+([str(folder/'tasks.bin')] if len(sys.argv)>1 else []),check=True)
if __name__=='__main__':run()
